# Discussing Simpler Options with Concrete Trade-Offs

During a review session, a team discovers that free shipping logic is written in two places: checkout and the order preview screen. One proposal is to build a Strategy Pattern with multiple classes, factories, and a registry to make it "easy to extend." Another proposal is to put the rule into a rules engine. Someone else wants to keep things as-is because both current snippets are only a few lines long.

No option should be chosen simply because a pattern name sounds right or because the line count is lower. The questions to answer are: **what actual problem is causing cost, which option solves it with the fewest concepts and most appropriate risk, and what trade-offs must we accept?**

This lesson belongs to the **Review and Maintenance** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to detect responsibility and maintainability risks; verify them with context, tests, and metrics, then choose appropriate refactorings instead of fixing mechanically. When reviewing code smells, the goal is not to build a more complex architecture, but to make future changes easier to understand, safer, and less costly.

Core focus of the lesson:

> **A simpler option is one with fewer concepts and lower operational cost while still satisfying verified requirements. Compare options against the real problem, clearly state what is gained, what must be traded off, and what evidence guides the choice.**

We will clarify the problem before proposing solutions, compare keeping as-is against local refactoring, policy extraction, Strategy, and a rules engine using a running TypeScript example, then document the decision and verification plan so future maintainers understand why the team chose it.

## 1. What Does "Simpler" Mean?

Simpler does not mean fewer lines of code, fewer classes, or fewer files. A simple design helps readers quickly answer:

- What is the system doing?
- Which rule determines the outcome?
- Who owns the data and behavior?
- When requirements change, where do we edit?
- How do we verify changes do not introduce bugs?
- If a production failure happens, how do we observe and recover?

A short implementation containing nested conditions, global state, and hidden side effects can be harder to maintain than a few clearly named functions. Conversely, a system with many interfaces, factories, and plugins can make a simple rule hard to trace.

### 1.1. Four Dimensions of Simplicity

| Dimension | Question | Good Signal |
| --- | --- | --- |
| **Conceptual** | How many abstractions must a reader understand to follow the flow? | Names and boundaries reflect the domain accurately |
| **Structural** | How many places must be edited to change a rule? | Clear owner, localized changes |
| **Operational** | Which additional services, configs, deployments, or monitoring are needed? | Operational cost proportional to value |
| **Verifiable** | Can behavior be tested independently? | Inputs/outputs and side effects have clear contracts |

### 1.2. Immediate Simplicity vs. Lifecycle Simplicity

Keeping two duplicated pieces of logic may be fastest today. Yet if the rule changes frequently, the team must remember to update both and test them in sync. Extracting a shared function adds one file and one dependency, yet can lower future change cost.

Conversely, building a generic configuration framework to handle two stable conditions can increase:

- Concepts to learn;
- Configurations to verify;
- Runtime paths;
- Potential failure modes;
- Debugging and onboarding costs.

Evaluate simplicity by **total lifecycle cost**, not just the line count of a diff.

### 1.3. No Single Option Is Always the Simplest

A pure function can be a great choice for a small, stable rule running in-process. A strategy plugin may fit if each customer installs an independent policy. A separate service may be needed when ownership, scaling, or isolation differ.

The key is **evidence of need**. Do not build abstractions for future requirements lacking signals; nor keep local workarounds once coordination costs have clearly emerged.

## 2. Start with the Problem, Not the Pattern

Before discussing options, write a brief four-part description:

1. **Current behavior:** what is the system doing?
2. **Concrete pain:** where are changes, bugs, or testing costing effort?
3. **Constraints:** what must be preserved or satisfied?
4. **Evidence:** which callers, tests, change history, incidents, or metrics confirm the pain?

Example:

| Component | Description |
| --- | --- |
| Current behavior | Checkout and preview both calculate free shipping eligibility |
| Pain | The two copies drifted on the minimum threshold after one change |
| Constraints | Results must match across both flows; no network calls in calculation |
| Evidence | Same policy edited in two files; a regression test caught differing outputs |

This description is more concrete than "code is duplicated, apply the Strategy Pattern."

### 2.1. Distinguishing Symptoms from Root Causes

| Symptom | Possible Root Cause | What to Verify |
| --- | --- | --- |
| Two similar code snippets | Same policy copied | Do they share an owner and change together? |
| Class with many methods | Multiple responsibility groups | Do methods share state and reasons to change? |
| Long constructor | Many dependencies | Is this a legitimate orchestrator or a class bundling workflows? |
| Method with many parameters | Many input concepts | Do parameters form a cohesive input concept? |
| Tests with many mocks | Excessive coupling | Are tests verifying behavior or implementation details? |
| One change edits many modules | Shotgun Surgery or broad contract | Do modules share one policy/owner? |

One symptom may have multiple causes. The right refactor must target the verified cause.

### 2.2. State Explicit Non-Goals Too

A good proposal clarifies scope:

- Goal: checkout and preview share the exact same rule;
- Non-goal: building a customer-configurable policy system;
- Goal: testing the free shipping threshold without a database;
- Non-goal: altering pricing, tax, or payment workflows.

Bounding scope prevents reviews from drifting into an architecture larger than needed.

## 3. Four Solution Levels Worth Comparing

When spotting a code smell, consider at least the levels below. You do not always have to implement all of them; the goal is to clarify why a given level of change is chosen.

| Level | Approach | When It May Fit | Costs / Trade-Offs |
| --- | --- | --- | --- |
| **A. Intentional keep** | Do not change code; document rationale and monitor | Pain is unproven or refactor risk outweighs benefit | Current issue may continue accumulating |
| **B. Local refactor** | Rename, Extract Function, clarify conditions, add tests | Small logic, clear boundaries | May not resolve multiple copying callers |
| **C. Extract shared policy/contract** | Move rule into a function/module with clear API | Multiple callers truly need identical semantics | Introduces shared dependency and requires owner management |
| **D. New abstraction/architecture** | Strategy, plugins, separate service, rules engine | Need independent variants, runtime extension, or separate ownership | More abstractions, deployment/config/testing/ops overhead |

### 3.1. "Keep As-Is" Is Also a Decision

Not every code smell needs immediate fixing. Keeping as-is can make sense when:

- Code rarely changes and carries low risk;
- Two similar snippets represent two different policies;
- Tests are not yet in place to protect behavior;
- Large refactoring increases release risk;
- An upcoming change will replace the component entirely;
- Expected benefits are lower than transition costs.

If keeping as-is, record the rationale and revisit condition. "Not doing it for lack of time" is not a clear enough engineering decision when risks are known.

### 3.2. Local Refactoring Is Often a Valuable First Step

Changes such as:

- Naming business conditions;
- Extracting pure functions;
- Replacing boolean flags with named options;
- Passing clock/config via inputs;
- Adding characterization tests;
- Removing verified unreachable branches;

can make code much more readable without introducing extra architectural layers.

### 3.3. Abstractions Must Have a Reason to Exist

An interface is useful when it:

- Creates a necessary boundary between caller and implementation;
- Enables genuine implementation substitution;
- Hides infrastructure details;
- Defines a stable contract;
- Centralizes an owned policy.

An interface that merely forwards a single call with no need for substitution adds indirection without reducing coupling.

## 4. Running Example: Duplicated Free Shipping Rule

Suppose the product has this policy:

- Orders from 300,000 VND qualify for free shipping;
- The policy applies only to the local zone;
- Remote orders still incur a fee;
- Checkout and preview must display the exact same result;
- The policy currently applies uniformly to all customers and needs no external configuration.

Two places currently hold copies:

~~~ts
// checkout-shipping.ts
export function checkoutShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote"
): number {
  if (zone === "local" && subtotalVnd >= 300_000) {
    return 0;
  }
  return zone === "local" ? 15_000 : 45_000;
}
~~~

~~~ts
// preview-shipping.ts
export function previewShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote"
): number {
  if (zone === "local" && subtotalVnd > 300_000) {
    return 0;
  }
  return zone === "local" ? 15_000 : 45_000;
}
~~~

The two functions look nearly identical yet differ at the boundary condition: checkout uses `>=`, preview uses `>`. An order at exactly 300,000 VND shows a fee in preview while getting free shipping at checkout.

This is concrete evidence of **Duplicate Code causing drift**, not merely two similar-looking snippets. Both represent one policy and must return the same result.

### 4.1. Defining Invariants Before Picking a Solution

Invariants to protect:

- Given the same subtotal and zone, preview and checkout return the same shipping fee;
- Local orders at 300,000 VND or above get free shipping;
- Local orders below the threshold pay 15,000 VND;
- Remote orders pay 45,000 VND under the current policy;
- The calculation function reads no database, calls no API, and does not mutate inputs.

Defining invariants first lets options be compared against the exact same criteria.

## 5. Comparing Options for the Shipping Example

### Option A — Keep Both Copies and Add Tests

Keep both functions and write tests for the same suite of cases in both places.

**Benefits:**

- Small diff;
- No changes to the dependency graph;
- Each flow can evolve independently if policies genuinely diverge.

**Trade-offs:**

- Two places still must be updated simultaneously;
- Tests catch drift only after code has been edited;
- Reviewers must remember to check both implementations;
- The shared-owner issue remains.

This option only makes sense if the two policies are about to diverge or sync costs are currently negligible with a reason to keep them separate. In this example, both callers require identical semantics, so keeping copies does not solve the root cause.

### Option B — Extract a Shared Pure Function

Place the policy into a small module so checkout and preview invoke the same function.

**Benefits:**

- A single source of decision for the same policy;
- Boundary thresholds tested in one place;
- Adds no runtime service or infrastructure dependencies;
- Readable call sites;
- Policy can change without editing two copies.

**Trade-offs:**

- Both callers depend on a shared module;
- The module requires a clear owner and contract;
- If the two flows later need different policies, they must be intentionally separated again;
- Version/compatibility management is needed if exported via a public package.

Given the current constraints, this is the simplest and best-fitting option.

### Option C — Strategy Pattern

Create a `ShippingPolicy` interface with `LocalShippingPolicy`, `RemoteShippingPolicy` classes, and a selection factory.

**Benefits:**

- Each policy can have its own implementation;
- Variants can be added without growing a central switch;
- Fits when policies carry distinct behaviors and dependencies.

**Trade-offs:**

- Adds interfaces, classes, factory, and wiring;
- Must test selection logic as well as each strategy;
- Readers must trace through the factory to find the active policy;
- For two fixed rules, structure can outweigh the logic.

Strategy fits better when multiple zones/partners use different algorithms, policies are chosen dynamically, or each policy has separate collaborators and lifecycles. A single local/remote threshold is insufficient evidence for creating a hierarchy.

### Option D — Rules Engine or Remote Configuration Service

Store the policy in config/rules engine so operators can change rules without deploying code.

**Benefits:**

- Thresholds can vary per campaign or tenant;
- Rules can be managed via business tooling;
- Supports multiple prioritized and ordered rules;
- Separates policy management permissions from code deployment permissions.

**Trade-offs:**

- Requires rule schemas, validation, and versioning;
- Introduces new failure modes: missing, invalid, or stale config;
- Needs caching, fallbacks, auditing, and observability;
- Tests must verify rule parsing/evaluation;
- May require UI, edit permissions, and approval workflows;
- Behavior is no longer directly visible in source code.

Choose a rules engine when runtime governance is a genuine need with an owner. If rules are stable with few variants, this service can cost far more than the problem it solves.

### 5.1. Summary Comparison Table

| Criterion | A. Keep copies | B. Shared pure function | C. Strategy | D. Rules engine |
| --- | --- | --- | --- | --- |
| New concepts | Few | Very few | More | Many |
| Drift prevention | Low | High | High if sharing strategy | High if sharing rule source |
| Adding complex variants | Must edit multiple copies | Function may grow over time | Good when policies are independent | Good for complex rules/configs |
| Runtime dependencies | None added | None added | Factory/wiring | Runtime config/rules |
| Testing | Test both copies | Test policy + callers | Test strategies + selection | Test parser, rules, and fallbacks |
| Operations | Low | Low | Medium | High |
| Rule changes without deploy | No | No | Depends on implementation | Possible |
| Fit for current need | Low | **High** | No evidence of need yet | No evidence of need yet |

### 5.2. Why Choose B?

The decision rests on verified constraints:

- Both callers must use one semantics;
- There is only one small policy;
- There is no requirement for runtime rule edits;
- There are not multiple independent implementations;
- No I/O is needed in the calculation;
- Tests can verify thresholds directly.

A pure function resolves drift with one decision source and low structural overhead. If multiple tenant-owned policies or runtime config needs emerge later, the team can evaluate Strategy/rules engine when new evidence appears.

## 6. Implementing the Chosen Simple Option

### 6.1. Extracting the Policy

~~~ts
// shipping-policy.ts
export type ShippingZone = "local" | "remote";

export type ShippingQuoteInput = Readonly<{
  subtotalVnd: number;
  zone: ShippingZone;
}>;

export type ShippingQuote = Readonly<{
  feeVnd: number;
  freeShippingApplied: boolean;
}>;

const FREE_SHIPPING_THRESHOLD_VND = 300_000;
const LOCAL_FEE_VND = 15_000;
const REMOTE_FEE_VND = 45_000;

export function quoteShipping(
  input: ShippingQuoteInput
): ShippingQuote {
  if (
    !Number.isSafeInteger(input.subtotalVnd) ||
    input.subtotalVnd < 0
  ) {
    throw new Error("Invalid subtotalVnd");
  }

  if (input.zone === "local") {
    const freeShippingApplied =
      input.subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;

    return {
      feeVnd: freeShippingApplied ? 0 : LOCAL_FEE_VND,
      freeShippingApplied,
    };
  }

  return {
    feeVnd: REMOTE_FEE_VND,
    freeShippingApplied: false,
  };
}
~~~

The function has clear inputs/outputs, knows nothing about its callers, and performs no I/O. Constant names show that thresholds and fees are policy data; with one stable policy, there is no need to create classes per constant.

### 6.2. Both Callers Sharing the Policy

~~~ts
// checkout-shipping.ts
import { quoteShipping } from "./shipping-policy";

export function checkoutShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote"
): number {
  return quoteShipping({ subtotalVnd, zone }).feeVnd;
}
~~~

~~~ts
// preview-shipping.ts
import { quoteShipping } from "./shipping-policy";

export function previewShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote"
): number {
  return quoteShipping({ subtotalVnd, zone }).feeVnd;
}
~~~

Both wrappers can remain if each module needs its own API or adds boundary behavior. If they merely forward one call without carrying distinct semantics, callers can invoke `quoteShipping` directly to eliminate the Middle Man.

### 6.3. Testing Policy at Boundary Thresholds

The **Vitest** snippets below are illustrative examples and have not been executed in this repository. When applying them, place modules into your actual project and use your real test configuration.

~~~ts
// shipping-policy.test.ts
import { describe, expect, it } from "vitest";
import { quoteShipping } from "./shipping-policy";

describe("quoteShipping", () => {
  it("charges local fee below threshold", () => {
    expect(quoteShipping({
      subtotalVnd: 299_999,
      zone: "local",
    })).toEqual({
      feeVnd: 15_000,
      freeShippingApplied: false,
    });
  });

  it("grants free local shipping at exact threshold", () => {
    expect(quoteShipping({
      subtotalVnd: 300_000,
      zone: "local",
    })).toEqual({
      feeVnd: 0,
      freeShippingApplied: true,
    });
  });

  it("grants free local shipping above threshold", () => {
    expect(quoteShipping({
      subtotalVnd: 300_001,
      zone: "local",
    }).feeVnd).toBe(0);
  });

  it("does not apply free shipping to remote", () => {
    expect(quoteShipping({
      subtotalVnd: 900_000,
      zone: "remote",
    })).toEqual({
      feeVnd: 45_000,
      freeShippingApplied: false,
    });
  });

  it("rejects negative subtotal", () => {
    expect(() => quoteShipping({
      subtotalVnd: -1,
      zone: "local",
    })).toThrow("Invalid subtotalVnd");
  });
});
~~~

Tests focus on behavior and boundaries. No database, payment, or email mocks are needed because the policy has none of those dependencies.

### 6.4. Testing That Both Callers Do Not Drift

~~~ts
import { expect, it } from "vitest";
import { checkoutShippingFee } from "./checkout-shipping";
import { previewShippingFee } from "./preview-shipping";

it("preview and checkout return identical fees for identical inputs", () => {
  for (const zone of ["local", "remote"] as const) {
    for (const subtotalVnd of [0, 299_999, 300_000, 300_001]) {
      expect(previewShippingFee(subtotalVnd, zone))
        .toBe(checkoutShippingFee(subtotalVnd, zone));
    }
  }
});
~~~

This test verifies the invariant between the two consumers. If both wrappers later gain distinct behaviors, maintain appropriate contract tests rather than forcing all implementations to match in every aspect.

## 7. Trade-Offs to Discuss Concretely

A useful review does not merely say "option B is simpler." It states **what is gained, what is lost, what risks exist, and who is accountable**.

### 7.1. Initial Development Cost

Compare:

- Number of files to edit;
- Number of callers to migrate;
- Whether data migration is needed;
- Whether public contracts must change;
- Whether new dependencies/configs are needed;
- Whether existing tests provide adequate protection.

A local refactor can be cheaper short-term. A shared abstraction can save effort once a policy is verified as shared across callers.

### 7.2. Future Change Cost

Ask:

- When the threshold changes, how many places need edits?
- Can one policy change without affecting other callers?
- Must a new consumer know internal implementation details?
- Is coordination across multiple teams/repositories required?
- Can changes be tested independently?

Do not forecast the future via imaginary features. Base assessments on the roadmap, change history, and emerged needs.

### 7.3. Operational Cost

A separate service/rules engine can add:

- Deployment pipelines;
- Network latency;
- Availability dependencies;
- Retries/timeouts/circuit breakers;
- Secrets and access control;
- Monitoring/alerting;
- On-call ownership;
- Config backup/versioning.

In return, it can provide independent scaling or ownership. Count only costs that actually arise in the architecture under evaluation.

### 7.4. Migration and Rollback Risk

If an option changes public APIs or schemas, evaluate:

- Can old consumers run alongside new consumers?
- Is dual-read/write needed?
- Can code roll back without rolling back data?
- Will emitted events be understood by old consumers?
- How long does the compatibility window last?
- Can rollout happen incrementally?

A "cleaner" design requiring a high-risk migration may not be the best choice for the current release.

### 7.5. Cognitive Cost

This is the cost maintainers pay to understand:

- Which interface invokes which implementation;
- Which factory selects which strategy;
- Where configuration lives;
- Which policy overrides which policy;
- Why multiple versions/adapters exist;
- Which boundaries error flows cross.

A good abstraction lowers cognitive cost by hiding irrelevant details. A weak abstraction merely scatters details across more files.

## 8. Which Columns Belong in a Trade-Off Table?

You do not need precise numeric scores for everything. A qualitative table can clarify choices sufficiently:

| Criterion | Evaluation Question | Evidence Needed |
| --- | --- | --- |
| Correctness | Are invariants and behaviors preserved? | Tests, domain rules, incidents |
| Maintainability | Where are edits made for future rule changes? | Callers, co-change, ownership |
| Complexity | How many concepts/indirections are added? | Classes, interfaces, flow graphs |
| Coupling | What do components depend on? | Dependency graph, API contracts |
| Testability | Can it be tested independently and deterministically? | Unit/contract/integration tests |
| Performance | Does it add I/O, allocations, or latency? | Benchmarks/profiles |
| Reliability | Does it add failure modes and recovery paths? | Timeouts, retries, fallbacks, SLOs |
| Security | Does it expand permissions or data exposure? | Threat models, authorization |
| Compatibility | Are existing consumers affected? | Schema diffs, consumer contracts |
| Operability | Who operates and debugs it? | Runbooks, metrics, on-call owner |
| Migration | Is a multi-step transition required? | Rollout/rollback plans |
| Reversibility | At what cost can the decision be undone? | Coupling, data migrations, contracts |

### 8.1. Weighted Scoring When Needed

For major decisions, teams can use a 1–5 scale and weights:

~~~text
weighted_score = sum(criteria_weight * option_score)
~~~

Yet record:

- Which criterion matters most;
- Why those weights are appropriate;
- Who scored and on what evidence;
- Uncertainty in the scores;
- Conditions that would alter the ranking.

Do not let scorecards create false precision. If an option carries an unacceptable security risk, a high total score cannot compensate for it.

### 8.2. Separating Hard Constraints from Preferences

Example:

- Hard constraint: v1 response must not change in this release;
- Hard constraint: payment commands must be idempotent;
- Preference: fewer classes;
- Preference: use a module instead of a separate service.

An option violating a hard constraint must be disqualified or require a scope change. Preferences can be weighed alongside trade-offs.

## 9. When Are Strategy, Rules Engine, or Separate Service Justified?

Do not avoid abstractions just to keep code short. A more complex option can be right when it solves a real need.

### 9.1. Strategy Fits When Multiple Independent Policies Exist

Signals:

- Multiple policy variants have distinct behaviors;
- Each policy has its own logic and tests;
- Selection depends on tenant, product, or context;
- Policies can be added without editing a central switch;
- Each policy has a clear owner.

Example:

~~~ts
interface ShippingPolicy {
  quote(input: ShippingQuoteInput): ShippingQuote;
}

class LocalShippingPolicy implements ShippingPolicy {
  quote(input: ShippingQuoteInput): ShippingQuote {
    const free = input.subtotalVnd >= 300_000;
    return {
      feeVnd: free ? 0 : 15_000,
      freeShippingApplied: free,
    };
  }
}

class RemoteShippingPolicy implements ShippingPolicy {
  quote(): ShippingQuote {
    return {
      feeVnd: 45_000,
      freeShippingApplied: false,
    };
  }
}
~~~

This illustrates the interface, not a complete implementation. With just two short, stable branches, a pure function can be easier to understand. When each policy has substantial behavior and separate collaborators, Strategy can help decouple them.

### 9.2. Rules Engine Fits When Rules Are Governed as Data

Signals:

- Business operators need to change rules without deploying code;
- Many conditions, priorities, effective dates, and exceptions exist;
- Auditing who changed a rule and when is required;
- Validation, approval, and versioning exist;
- Someone owns the rule model and management tooling.

Without these needs, a rules engine can create a configuration language that only developers understand.

### 9.3. Separate Service Fits When Operational Boundaries Exist

A separate service can make sense when:

- Scaling profiles differ;
- Security/isolation requirements differ;
- Team ownership is independent;
- Release cadences differ;
- Stable API contracts exist;
- Operational, monitoring, and incident-response capabilities are ready.

Splitting a service just to make classes smaller is not strong enough justification. Distributed systems add network failures, latency, deployment coordination, and data consistency overhead.

### 9.4. Configuration Files Fit Small, Infrequently Changing Policies

A configuration table can suffice if:

- Rules are simple;
- Parameters vary by environment;
- No expression engine is needed;
- Validation can happen at startup;
- Config versioning/rollout is controlled.

Do not turn configuration into hidden code with deeply nested conditions and no type checking.

## 10. Two Similar Snippets Should Not Always Be Merged

A point requiring care during review: **syntactic similarity does not always mean identical responsibility**.

Examples:

- Delivery fees and return fees both check distance conditions, yet have different owners and semantics;
- API validation and domain validation may look partially alike, yet differ in boundaries and errors;
- Two reports format currency identically, yet follow different contractual rounding rules;
- Two workflows currently share one condition, yet the roadmap confirms diverging policies.

### 10.1. Questions to Verify True Duplication

- Do the two snippets share the same business meaning?
- When the rule changes, are both expected to change simultaneously?
- Who owns the rule?
- Do they share the same data source and evaluation timing?
- Is the current difference a bug or intentional?
- Do consumers need independent behavior?

If these remain unanswered, keep them as-is or add tests/notes to investigate; do not merge based on text similarity.

### 10.2. Duplication Can Be Intentional to Decouple Evolution

Two modules may copy a small snippet because they belong to two different bounded contexts. Sharing a function can couple two domains that ought to evolve independently.

Trade-off:

| Keep duplication | Use shared abstraction |
| --- | --- |
| Callers stay independent | Single place managing semantics |
| Can diverge over time | Changes propagate to all consumers |
| No shared dependency needed | Version/ownership management required |
| Bug fixes may need repeating | Bug fixes are centralized |
| Fits when policies are distinct | Fits when invariants are truly shared |

Choose by semantics and ownership, not by percentage of matching lines.

## 11. Assessing Refactoring Risk

An option may offer maintenance benefits while still altering behaviors, contracts, or operations. Assess risks before implementation.

### 11.1. Correctness Risks

- Boundary conditions shift;
- Side-effect ordering changes;
- Validation runs earlier or later;
- Null/undefined/default handling changes;
- Rounding, timezone, or currency changes;
- Race conditions emerge from split transactions.

### 11.2. Compatibility Risks

- Public methods/fields removed;
- Response/event schemas altered;
- Consumers outside the repository not updated;
- Old configs fail to parse;
- SDK behaviors change.

### 11.3. Operational Risks

- Added services or network dependencies;
- Added caches and invalidation;
- Added failure-prone configs;
- Added retries or queues;
- Missing dashboards/runbooks;
- Unclear on-call team.

### 11.4. Migration Risks

- Old data unreadable;
- Inconsistent dual-writes;
- Rollback unable to restore data;
- Consumers migrating on different schedules;
- Old events still sitting in queues.

### 11.5. Reducing Risk Through Small Steps

Changes can be sequenced:

1. Add characterization tests;
2. Extract the function while preserving behavior;
3. Migrate one caller;
4. Compare old/new outputs;
5. Migrate remaining callers;
6. Remove old code once unreferenced;
7. Monitor metrics/errors post-release.

Changes do not necessarily require multiple releases if small and well-protected; the goal is reducing blast radius proportional to actual risk.

## 12. Reviewing with Questions Instead of Slogans

Instead of saying:

- "This code violates SOLID";
- "Apply Strategy";
- "This class is too big";
- "We should use microservices";
- "This isn't clean code";

ask answerable questions:

- "Must these two callers always apply the same threshold?"
- "Is there a test proving the output at exactly 300,000?"
- "If a third zone is added, will the policy genuinely need a separate implementation?"
- "Who needs to change rules without deploying code?"
- "What failure modes does a rules engine add, and who operates it?"
- "Does a pure function satisfy the current constraints?"
- "If kept as-is, what drift risk remains?"

### 12.1. Writing a Review Comment

A helpful review comment typically contains:

1. **Observation:** what in the current code causes difficulty;
2. **Impact:** why it affects callers/tests/maintenance;
3. **Proposal:** one concrete option;
4. **Trade-offs:** considerations or open questions.

Example:

~~~text
Both preview and checkout use the same free shipping threshold,
yet their boundary conditions differ (>= vs. >). An order at exactly
300,000 VND can therefore display two different results.

Could we extract a shared pure function and test below, at, and
above threshold? Strategy/rules engine seem unnecessary right now
since there is only one stable policy.

If the two flows genuinely need different policies, please document
owners and semantics so keeping two implementations is intentional.
~~~

This comment states evidence and opens discussion without imposing a pattern.

### 12.2. Distinguishing Mandatory Requests from Suggestions

In reviews:

- **Must fix:** correctness bugs, security issues, data loss, contract breaks, or violations of agreed constraints;
- **Should consider:** evidenced maintainability risk that can be temporarily accepted;
- **Question:** author clarification needed on behavior/ownership;
- **Nit:** minor style or readability detail, non-blocking unless a policy requires it.

Clear categorization tells the author what blocks merge versus what is a design choice.

## 13. Documenting Decisions for Future Maintainers

For decisions with significant impact, write a brief decision note or Architecture Decision Record (ADR). Not every Extract Function needs an ADR.

### 13.1. Minimum Contents

- **Context:** problem and constraints;
- **Decision:** which option was chosen;
- **Alternatives:** what else was considered;
- **Trade-offs:** what is gained and what is lost;
- **Evidence:** tests, metrics, callers, incidents;
- **Consequences:** follow-up work and remaining risks;
- **Revisit trigger:** conditions requiring re-evaluation.

### 13.2. Decision Note Example

~~~markdown
# ADR: Shared Free Shipping Policy

## Context
Checkout and preview held two copies of the same policy whose boundary
conditions drifted apart. Both flows must return identical results.

## Decision
Extract quoteShipping as a pure function in the shipping-policy module.
Both callers invoke the shared function.

## Alternatives
- Keep two copies and add synchronized tests.
- Use Strategy classes per zone.
- Move the rule into a rules engine/config service.

## Trade-offs
- Single decision source and centralized threshold tests.
- Both callers depend on the shared policy module.
- Runtime rule editing is not supported under this decision.

## Evidence
- Regression at exact threshold subtotal.
- No requirement for per-tenant policies or a runtime editor.

## Revisit when
- Multiple independent per-tenant/partner policies emerge.
- Business needs rule changes without deployments.
- Policies require separate dependencies or lifecycles.
~~~

A decision note is not an immutable contract. When constraints change, the team can revise the decision and record why.

### 13.3. Explicitly Recording Unknowns

If consumer counts are unknown, write "consumers outside the repository unverified." If unbenchmarked, write "no performance measurements yet." Never turn assumptions into facts just to make comparison tables look complete.

## 14. Quantifying Trade-Offs Without False Precision

When comparing, estimate using ranges or tiers:

| Item | Option B: Shared function | Option D: Rules engine |
| --- | --- | --- |
| Initial code changes | Low | High |
| New components to operate | None | Rules service/config pipeline |
| Rule update turnaround | Requires deploy | Potentially deployless |
| New failure modes | Mostly in-process bugs | Network/config/cache/versioning |
| Additional tests needed | Unit + caller contracts | Rule parser + integration + fallback |
| Ownership | Current module owner | Needs rule platform/business owner |
| Scalability of rules | Sufficient for small rule sets | Good for large, varying rule sets |

If data is absent, use "low/medium/high" with rationale. Do not write "saves 37% of time" without measuring.

### 14.1. Estimating Likelihood and Impact

A simple risk matrix:

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| Two callers drift on policy | Already happened | Medium/High | One shared function and boundary tests |
| Shared module causes coupling | Low in current scope | Medium | Small API, clear owner |
| Need runtime policy in future | Undetermined | Medium | Clear revisit triggers |
| Rules service unavailable | Only in Option D | High depending on checkout | Avoid adding service before needed |

Do not use scores to hide uncertainty. If impact is high, mitigate the risk even when likelihood is low.

### 14.2. Counting Total Cost of Ownership

When evaluating a service/rules engine, account for:

- Building;
- Deployment;
- On-call;
- Monitoring;
- Security reviews;
- Documentation;
- Upgrades;
- Data/config migrations;
- Incident response;
- Cross-team coordination cost.

A new component is not free simply because it can be reused.

## 15. Reversibility and the Cost of Delaying Decisions

Some decisions are easily reversible:

- Renaming private functions;
- Extracting pure functions;
- Adding tests;
- Splitting files within the same module.

Some decisions are hard to reverse:

- Public API contracts;
- Database schemas for external consumers;
- Published event semantics;
- Splitting services and distributing ownership/data;
- Persisting data in formats hard to migrate.

### 15.1. For Easily Reversible Decisions

Try a small solution, measure results, and learn from the change. No complete framework design is needed before demand exists.

### 15.2. For Hard-to-Reverse Decisions

Invest extra time:

- Identify consumers/owners;
- Check compatibility;
- Build prototypes;
- Test migrations;
- Plan rollback/roll-forward;
- Document decisions and assumptions.

### 15.3. Do Not Defer Indefinitely

Keeping a code smell has costs: recurring bugs, change lead time, brittle tests, and people who understand the code leaving the team. If evidence shows rising pain, plan remediation rather than endlessly waiting for a perfect architecture.

## 16. Post-Review: Checking Whether the Decision Worked

A decision does not end at PR merge. Post-release, check:

- Regressions or new defects;
- Number of places needing edits when policy changes;
- Review/test turnaround time;
- New dependencies;
- Latency and failure rates if I/O was added;
- Caller comprehension;
- Whether unexpected workarounds became necessary.

### 16.1. Useful Metrics

| Metric/Evidence | What It Checks | Caution |
| --- | --- | --- |
| Co-change | Do modules keep changing together? | Requirements may intentionally relate |
| Churn | Is an area undergoing rapid edits? | Formatting/generated code adds noise |
| Regression count | Did refactoring break behavior? | Classify severity and root cause |
| Test duration/flakiness | Did feedback improve? | Fast tests alone do not prove good design |
| Number of policy copies | Do duplicate decision sources remain? | Different-semantics policies should not be forced together |
| Dependency count/graph | Are boundaries cleaner? | Low counts may just mean a façade hides dependencies |
| Change lead time | Do policy changes take fewer steps? | Compare similar types of changes |
| Operational incidents | Did new components add failure modes? | Requires adequate telemetry and classification |

### 16.2. Goal-Based Before/After Comparison

For the shipping example:

| Goal | Before | After extracting function |
| --- | --- | --- |
| Policy source | Two copies | One function |
| Boundary threshold | Drifted | Single condition |
| Policy tests | Two places, drift risk | One centralized test suite |
| New runtime service | No | No |
| Runtime configuration | No | No |
| Caller dependency | Per-implementation | Shared policy module |

This is a structural comparison, not a performance measurement. If reducing latency was the original goal, separate real benchmarks are required.

## 17. Review Scenarios and Simpler Options

### Scenario A — Proposing Strategy for Two Stable Branches

A method has two local/remote branches, each a few lines long.

**Hint:** one function may suffice. Introduce Strategy only when multiple independent policies, dynamic selection, or distinct behaviors/dependencies exist.

### Scenario B — Duplicate Code Across Two Bounded Contexts

Two modules have identical validation logic, yet one handles onboarding and the other handles fraud screening.

**Hint:** verify semantics and owners. If they have different reasons to change, intentional duplication may be cheaper than a shared abstraction.

### Scenario C — Large Class Because a Workflow Has Many Steps

An application service coordinates inventory, payment, order, and outbox.

**Hint:** many dependencies can be a legitimate orchestrator responsibility. Check whether the class mixes in domain policies or presentation; extract those and keep the workflow if cohesion is clear.

### Scenario D — Proposing Microservices to Fix a Large Class

An 800-line class holds payment, tax, and receipts.

**Hint:** start by grouping responsibilities and boundaries within the same process. A separate service is only justified when ownership, scaling, security, or releases must be independent and the team is ready to operate distributed systems.

### Scenario E — Rules Engine Because Business Wants to Adjust Thresholds

The free shipping threshold changes monthly and operators need to adjust it per tenant.

**Hint:** schema-validated, versioned, approval-gated configuration may suffice before deploying a general rules engine. Compare actual rule needs against governance costs.

### Scenario F — Keeping Two Copies Because Tests Are Missing

Two similar functions lack characterization tests.

**Hint:** add tests for behaviors and boundaries first; extract afterward. Do not merge before knowing whether both functions share semantics.

### Scenario G — Bundling All Parameters into One Object

A method takes eight parameters; someone proposes creating a `Context` object containing every dependency and config.

**Hint:** create a Parameter Object only if fields form a cohesive concept. Do not use an object to hide the dependency graph.

### Scenario H — Adding a Cache Without Benchmarking

A query has normal latency, yet the team proposes adding a cache and invalidation layer.

**Hint:** measure first, identify bottlenecks and freshness requirements. Caches introduce consistency/failure modes; add only when benefits are proven.

### Scenario I — Splitting a Class into Many Wrappers

One service is split into seven classes, each forwarding a single method.

**Hint:** check ownership and semantics. Without distinct boundaries or behaviors, re-merge or remove Middle Man.

### Scenario J — Public API Needs a Field Changed

The team wants to delete the old field immediately to keep the API clean.

**Hint:** identify external consumers, deprecation, aliases, and migration windows. Compatibility can outweigh schema tidiness in a single release.

### Scenario K — Unclear Whether to Refactor

A long method rarely changes, has stable tests, and has no bugs.

**Hint:** it can be kept as-is, recording rationale and a revisit trigger. Prioritize hotspots with high churn/incidents instead.

### Scenario L — Refactoring Reduces LOC but Increases Indirection

A 60-line function is split into 12 small classes.

**Hint:** compare cognitive load, call graphs, testability, and ownership. If readers must jump across many files to follow one flow, the change may make the design harder.

## 18. Workflow for Discussing Options in Code Review

~~~mermaid
flowchart TD
    A["Detect smell or refactor proposal"] --> B["Describe behavior, pain, and constraints"]
    B --> C["Gather evidence: callers, tests, history, metrics"]
    C --> D["Propose keeping as-is and smallest option"]
    D --> E["Compare against larger abstraction/architecture if justified"]
    E --> F["Document benefits, costs, risks, and assumptions"]
    F --> G{"Does an option satisfy hard constraints?"}
    G -- "No yet" --> H["Clarify constraints or narrow scope"]
    H --> D
    G -- "Yes" --> I["Select option best supported by evidence"]
    I --> J["Test, roll out, and record revisit trigger"]
    J --> K["Monitor post-release outcomes"]
~~~

### Step 1 — Describe the Problem by Behavior

State what is wrong or costly. Avoid starting with "need to apply pattern X."

### Step 2 — Identify Constraints

Record behaviors to preserve, compatibility, latency, security, ownership, deadlines, and scope.

### Step 3 — Gather Evidence

Inspect callers, tests, call graphs, co-change, churn, incidents, and relevant metrics. Separate verified facts from assumptions.

### Step 4 — Propose the Smallest Option

Always check whether tests, Extract Function, a pure policy, or a smaller API solves it. Only then consider Strategy, a rules engine, or a separate service.

### Step 5 — State Concrete Trade-Offs

Compare correctness, maintenance, complexity, runtime, reliability, compatibility, migration, and operability.

### Step 6 — Choose and Document the Decision

Record the chosen option, rejected options, and rationale. State conditions that could change the decision.

### Step 7 — Verify After Deployment

Run tests, roll out according to risk, and track metrics tied to the initial pain.

## 19. Checklist for Discussing Simpler Options

- [ ] Described current behavior and concrete pain.
- [ ] Distinguished symptoms from root causes.
- [ ] Recorded constraints and non-goals.
- [ ] Verified with callers, tests, history, metrics, or incidents.
- [ ] Considered intentional keeping as-is.
- [ ] Checked local refactoring before adding major abstractions.
- [ ] Compared shared function, Strategy, config/rules engine, or separate service when relevant.
- [ ] Confirmed duplicated snippets share semantics and owner.
- [ ] Stated benefits and costs for each option.
- [ ] Accounted for cognitive load, runtime dependencies, and operability.
- [ ] Considered compatibility, migration, rollout, and rollback.
- [ ] Separated hard constraints from preferences.
- [ ] Recorded assumptions and unknowns.
- [ ] Selected option by evidence, not pattern popularity.
- [ ] Wrote a decision note when the choice has long-term impact.
- [ ] Specified a trigger to revisit the decision.
- [ ] Tested behavior and monitored post-release results.

### Takeaways

**Discussing a simpler option starts from the problem, constraints, and evidence, not from a pattern.** Compare keeping as-is, local refactoring, policy extraction, and larger architectures on the same criteria: correctness, cost of change, coupling, testability, runtime, operations, compatibility, and migration. For two copies of a stable shipping rule, a shared pure function resolves drift with fewer concepts than Strategy or a rules engine. Yet duplication across two differently owned domains may be worth keeping; an orchestrator may legitimately need many collaborators; a rules engine may make sense when business needs runtime rule governance. Record benefits, trade-offs, assumptions, and revisit triggers, then verify post-release. **Good design is the choice matching verified needs and lifecycle costs—neither the pattern-heaviest architecture nor the shortest line count.**
