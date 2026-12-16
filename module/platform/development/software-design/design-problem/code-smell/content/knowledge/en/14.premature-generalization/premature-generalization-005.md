# Simplifying Based on Confirmed Use Cases

> **Chapter:** Premature Generalization  
> **Focus:** Identify abstraction layers, configurations, and extension points built for variants lacking sufficient evidence of need. Analyze use cases, callers, boundaries of change, and tests before simplifying the design; retain flexibility when it genuinely serves a confirmed contract or requirement.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **Premature Generalization** and its relationship to **Speculative Generality**, **Lazy Class**, **Middle Man**, **Large Class**, and **Shotgun Surgery**.
2. Distinguish **future possibilities** from **confirmed use cases or extension points** using requirements, callers, change history, tests, and integration contracts.
3. Spot signs of premature generalization: single-use interfaces of unclear value, factories/registries with no actual choice to make, unused configuration flags, generic types that obscure the API, or forwarding classes carrying no responsibility.
4. Propose a **just-enough** design for existing situations, using functions, modules, data types, parameter objects, or domain classes according to responsibility rather than applying the same design pattern to every problem.
5. Refactor in small steps with behavior-preserving tests, while recognizing when **abstraction needs to be added** as real variants emerge.

## 1. What Is Premature Generalization?

**Generalization** means finding a shared model for multiple cases in order to express rules consistently and allow adding variants without modifying too many places. It is not inherently wrong: a good abstraction can make a system easier to change.

**Premature Generalization** appears when a team designs generality **before having sufficient evidence of variants and usage needs**, increasing the number of concepts, dependencies, classes, parameters, or paths to understand without delivering proportional value.

For example, an application currently only needs to check whether a course enrollment qualifies for a certificate, yet the code is structured as:

~~~text
CertificateController
    → EligibilityEngineFactory
    → RuleRegistry
    → RuleResolver
    → DefaultCertificatePolicy
    → RuleStrategy[]
    → RuleEvaluator
~~~

If all of this merely executes **three fixed conditions of one program** and nowhere actually selects rules or swaps strategies, these layers can make it hard for readers to answer: **"When does a learner earn a certificate?"**

Still, a multi-layer diagram **is not enough to conclude a mistake**. If the application has multiple programs with distinct policies, partner-provided plugins, or requirements to configure time-versioned policies, the registry/factory may be protecting a real need.

**Accurate diagnosis means finding the gap between the current design and confirmed use cases**, not counting interfaces or classes and deleting them.

### 1.1. Looking at the Cost of Unused Flexibility

| Manifestation | Potential Cost | Verification Question |
| --- | --- | --- |
| Interface with one implementation | Readers must traverse extra names and contracts. | Does it isolate I/O, create a test seam, or serve as an API for an independent consumer? |
| Factory calling a fixed constructor | Adds navigation steps and wiring sites. | Is there real variant, lifecycle, or implementation-selection logic? |
| Registry registering one rule set at startup | Hard to trace ordering and decision sources. | Are there plugins, changing configs, or partners registering rules? |
| Generic type with many type parameters | Hard-to-read signatures, long and obscure type errors. | Are there multiple real data structures needing the same abstraction? |
| Flags **futureMode**, **enableNextProvider** | Many branches lacking business tests or callers. | Does the flag have a real activation case, owner, and rollout plan? |
| Multiple forwarding-only wrappers | Increases file count, DI bindings, mocks, and edit sites. | Does the wrapper hold clear contract boundaries, instrumentation, or ownership? |
| Config for unchanging rules | Creates operational, validation, and versioning overhead. | Who changes the config, when, and within what scope? |

An abstraction can have **little code yet high cognitive cost**. Conversely, a moderately long function cohesive around a single business rule can be simpler than an entire rule engine.

## 2. What Does "Confirmed" Mean?

Not every "we might need this later" remark is a requirement. To simplify responsibly, classify evidence by specificity and scope.

### 2.1. Levels of Evidence

| Level | Signal | Design Decision to Consider |
| --- | --- | --- |
| **Active in production** | Two real providers exist, two policies run in production, or two callers have distinct contracts. | Design must serve both; choose an abstraction clear enough to avoid duplicating decisions. |
| **Committed** | Approved requirement with acceptance criteria, release version, owner, and delivery schedule. | Creating a seam/organization upfront may make sense if deferral raises risk; not necessarily a full framework. |
| **Near-term evidence** | Change history shows policies shift frequently; concrete spike or integration contract exists. | Keep clear boundaries and just-enough substitutability; avoid assuming arbitrary variants. |
| **Hypothetical possibility** | "Who knows, someday there might be 20 program types." | Prefer a simple, well-tested solution easy to refactor when real demand arrives. |
| **No users** | Interface/factory/flag exists with no callers, configs, plugins, or purposeful tests. | Investigate hidden consumers and contracts; if valueless, consider simplifying. |

**Confirmation** is more than a ticket existing. An unapproved proposal, an ownerless TODO comment, or a mockup of a future feature can aid discussion, yet does not create a **contract that must be implemented**.

### 2.2. Confirming with Specific Questions

Before choosing a generalized design, ask:

1. **Who uses it?** Which users, internal teams, services, partners, or tests genuinely need this capability?
2. **What does it do?** What are the input scenarios, observable behaviors, and expected outcomes?
3. **Where do they differ?** Do two variants alter the same decision, or only interfaces, data, or orchestration order?
4. **When does it take effect?** Does the need exist now, is it locked for the next release, or is it still speculation?
5. **Who is allowed to extend?** Only the team editing code, or must plugins/customers implement a public API?
6. **What behavior must be preserved?** Validation order, error reasons, transactions, data snapshots, and configuration timing?
7. **What is the cost of deferring abstraction?** Would adding the second variant truly require widespread edits, hard migrations, or broken contracts?

If these cannot be answered, designing a **cohesive, well-tested core with clear responsibility boundaries** is usually safer than building a framework for every imaginable scenario.

### 2.3. Do Not Equate "No Caller Seen" with "No Demand"

A class or interface can be invoked indirectly through:

- Dependency injection containers and composition roots.
- Plugin registries, manifests, or type names in configuration.
- Frameworks scanning annotations/decorators automatically.
- Consumers in another repository, package, or organization.
- Test fakes or substitute adapters for an impure dependency.
- Schedulers, event buses, queue workers, or generated code.

Therefore, before removing an extension point, check **the scope of real consumers**. Finding no static imports in one repository does not prove a public API or runtime hook is unused.

## 3. Distinguishing Good Abstractions from Premature Generalization

A good abstraction usually names **an existing variant, invariant, or boundary of change**. A speculative abstraction often introduces extra concepts to handle unknown situations.

| Question | Sign of a Useful Abstraction | Sign of Premature Generalization |
| --- | --- | --- |
| **Are there multiple real cases?** | Confirmed cases exist with clear differences. | Only one case exists, yet the API supports infinite undefined types. |
| **Is the boundary of change stable?** | Variants share a contract while internal logic differs. | Contract was guessed from one sample and breaks repeatedly when the first variant arrives. |
| **Are there independent users?** | A module/partner needs a stable contract decoupled from implementations. | No consumers exist outside a factory calling itself. |
| **Does it have testing value?** | Can fake clocks, gateways, or repositories to control time and errors/I/O. | Mocking many forwarding-only layers makes tests harder to follow. |
| **Are there domain invariants?** | Value objects/entities keep data and behavior valid. | Many classes contain only getters/setters while domain logic remains scattered. |
| **Are real changes easier?** | Adding a conforming case requires local edits and clear tests. | Changing a simple condition forces editing registry, factory, interface, and multiple configs. |
| **Can readers understand it?** | API reveals responsibility, decision source, and execution path. | Tracing a chain of strategy/provider/resolver is needed to see a simple comparison. |

### 3.1. There Is No "Two-Implementation Rule"

A rule like "only create an interface after having two implementations" sounds reasonable. Yet it is only a heuristic, not a law:

- A **PaymentGateway** interface may be needed immediately with **one** real payment gateway because use cases need to simulate failures and isolate external SDKs.
- A public plugin API may be needed before partners submit their first implementation because it is a **committed contract**.
- Two existing fee classes do not automatically need a Strategy if a short, clear, stable conditional expression suffices.
- Two syntactically similar code blocks belonging to different policies should not be merged merely because "two repetitions" exist.

**Implementation count is a signal to ask questions, not a decision criterion.**

### 3.2. YAGNI, KISS, and DRY Must Be Applied Together

- **YAGNI (You Aren't Gonna Need It):** do not build features or extension mechanisms for unproven needs.
- **KISS (Keep It Simple):** choose the structure with the lowest cognitive burden that accurately expresses business logic and protects behavior.
- **DRY (Don't Repeat Yourself):** avoid defining **the same decision or knowledge** in multiple places that can drift apart.

Misapplying them creates problems:

| Misinterpretation | Consequence | Better Perspective |
| --- | --- | --- |
| "YAGNI means drop all interfaces." | Business logic depends directly on payment gateways, databases, or real clocks. | Keep I/O boundaries needed for testing, contracts, and confirmed provider swaps. |
| "KISS means fewest lines." | One giant function mixing calculations, permissions, and I/O. | Simplicity of **responsibility and comprehension path**, not just LOC. |
| "DRY means merge everything that looks similar." | Coincidentally matching policies get locked together despite changing independently. | Merge only when they truly share **a single source of knowledge**. |
| "All extensibility is good." | Unused factories, registries, flags, and configs make the system hard to edit. | Extend along variants with evidence, not for pattern prestige. |

## 4. Running Example: Certificate Eligibility System with One Rule Set

Suppose a learning platform **has confirmed a single use case**: checking whether a learner is eligible for a course certificate. The illustrative contract is:

1. The learner account must have status **ACTIVE**; **SUSPENDED** accounts are ineligible.
2. All required lessons in the course must be marked completed.
3. The final exam score must be **70/100 or higher**, including exactly 70.
4. If multiple conditions fail, prioritize the reason in order: **NOT_ACTIVE**, **MISSING_REQUIRED_LESSON**, **LOW_SCORE**.
5. Output contains only **eligible** and, when ineligible, **reason**. This check does not issue certificates, write to the database, or send emails.

These are **hypothetical rules for the lesson**, not the certification policy of a real platform. The example assumes inputs are validated at the entry boundary: required lessons list is non-empty, IDs are valid, and score is a finite number in 0–100. Changing validation rules must be handled separately, not silently slipped into simplification.

### 4.1. Data Signatures and Output

~~~typescript
type LearnerStatus = "ACTIVE" | "SUSPENDED";

type EnrollmentSnapshot = Readonly<{
  learnerStatus: LearnerStatus;
  requiredLessonIds: readonly string[];
  completedLessonIds: readonly string[];
  finalScore: number;
}>;

type IneligibilityReason =
  | "NOT_ACTIVE"
  | "MISSING_REQUIRED_LESSON"
  | "LOW_SCORE";

type EligibilityResult =
  | { eligible: true }
  | { eligible: false; reason: IneligibilityReason };
~~~

Two notes:

- The **reason** output is part of observable behavior. Refactoring must not reorder conditions merely because the rules look independent.
- **Readonly** lets TypeScript catch property assignments via variables of this type; it does not validate JSON or freeze all data at runtime.

### 4.2. Before: Rule Engine, Registry, and Factory Despite Only One Policy

The following initial code works, yet contains many layers to select a rule set that is currently fixed.

~~~typescript
interface EligibilityRule {
  check(input: EnrollmentSnapshot): IneligibilityReason | null;
}

class ActiveLearnerRule implements EligibilityRule {
  check(input: EnrollmentSnapshot): IneligibilityReason | null {
    return input.learnerStatus === "ACTIVE" ? null : "NOT_ACTIVE";
  }
}

class AllRequiredLessonsRule implements EligibilityRule {
  check(input: EnrollmentSnapshot): IneligibilityReason | null {
    const completed = new Set(input.completedLessonIds);
    const missing = input.requiredLessonIds.some(
      lessonId => !completed.has(lessonId)
    );
    return missing ? "MISSING_REQUIRED_LESSON" : null;
  }
}

class MinimumScoreRule implements EligibilityRule {
  constructor(private readonly minScore: number) {}

  check(input: EnrollmentSnapshot): IneligibilityReason | null {
    return input.finalScore >= this.minScore ? null : "LOW_SCORE";
  }
}

class EligibilityEngine {
  constructor(private readonly rules: readonly EligibilityRule[]) {}

  evaluate(input: EnrollmentSnapshot): EligibilityResult {
    for (const rule of this.rules) {
      const reason = rule.check(input);
      if (reason !== null) {
        return { eligible: false, reason };
      }
    }
    return { eligible: true };
  }
}

class EligibilityRuleRegistry {
  private readonly factories = new Map<
    string, () => EligibilityRule
  >();

  register(key: string, factory: () => EligibilityRule): void {
    this.factories.set(key, factory);
  }

  create(key: string): EligibilityRule {
    const factory = this.factories.get(key);
    if (!factory) throw new Error("Unknown eligibility rule");
    return factory();
  }
}

class CertificatePolicyFactory {
  constructor(private readonly registry: EligibilityRuleRegistry) {}

  create(policyName: string): EligibilityEngine {
    if (policyName !== "default") {
      throw new Error("Unknown certificate policy");
    }
    return new EligibilityEngine([
      this.registry.create("active-learner"),
      this.registry.create("required-lessons"),
      this.registry.create("minimum-score")
    ]);
  }
}

function buildDefaultEligibilityEngine(): EligibilityEngine {
  const registry = new EligibilityRuleRegistry();
  registry.register("active-learner", () => new ActiveLearnerRule());
  registry.register("required-lessons", () => new AllRequiredLessonsRule());
  registry.register("minimum-score", () => new MinimumScoreRule(70));
  return new CertificatePolicyFactory(registry).create("default");
}
~~~

**Analysis based on assumed evidence:**

| Layer | Current Value | Questions to Verify |
| --- | --- | --- |
| **ActiveLearnerRule** | Expresses one condition. | Are there variants or callers needing to run this rule separately? |
| **AllRequiredLessonsRule** | Expresses lesson-completion condition. | Do multiple programs reuse this rule under different contracts? |
| **MinimumScoreRule** | Takes score threshold via constructor. | Is this threshold actually configurable or always 70? |
| **EligibilityEngine** | Checks rules in order, returning the first reason. | Are there truly multiple rule chains needing composition? |
| **EligibilityRuleRegistry** | Maps string → rule factory. | Do any plugins/dynamic registrations use the registry? |
| **CertificatePolicyFactory** | Currently accepts only **default**. | Does any site select another policy or need versioning? |

If the entire product only calls **buildDefaultEligibilityEngine().evaluate(input)**, with no plugins, no rule configuration, and no public contracts, the registry/factory parts are candidates for **Speculative Generality**. However, **the ordering of the three conditions** is a real requirement: when simplifying, preserve this exact order.

### 4.3. Path Map Before Changes

~~~mermaid
flowchart TD
    A["Input EnrollmentSnapshot"] --> B["CertificatePolicyFactory: default"]
    B --> C["EligibilityRuleRegistry"]
    C --> D["EligibilityEngine"]
    D --> E{"Learner ACTIVE?"}
    E -- "No" --> F["NOT_ACTIVE"]
    E -- "Yes" --> G{"All required lessons done?"}
    G -- "No" --> H["MISSING_REQUIRED_LESSON"]
    G -- "Yes" --> I{"Score >= 70?"}
    I -- "No" --> J["LOW_SCORE"]
    I -- "Yes" --> K["eligible = true"]
~~~

The diagram shows that **the real decisions** consist solely of three ordered conditions. The registry and factory add no business branches in the confirmed use case; they just select the exact same fixed path.

### 4.4. After: One Pure, Clear, Domain-Named Policy Function

~~~typescript
const MIN_CERTIFICATE_SCORE = 70;

function evaluateCertificateEligibility(
  input: EnrollmentSnapshot
): EligibilityResult {
  if (input.learnerStatus !== "ACTIVE") {
    return { eligible: false, reason: "NOT_ACTIVE" };
  }

  const completedLessonIds = new Set(input.completedLessonIds);
  const missingRequiredLesson = input.requiredLessonIds.some(
    lessonId => !completedLessonIds.has(lessonId)
  );

  if (missingRequiredLesson) {
    return { eligible: false, reason: "MISSING_REQUIRED_LESSON" };
  }

  if (!(input.finalScore >= MIN_CERTIFICATE_SCORE)) {
    return { eligible: false, reason: "LOW_SCORE" };
  }

  return { eligible: true };
}
~~~

What is preserved:

- The exact **three conditions** and **failure reason precedence**.
- Threshold **70** named after the policy rather than a meaningless **DEFAULT_NUMBER** constant.
- Still uses a **Set** so duplicate lesson completions do not skew coverage checks.
- No added I/O or changes to input validation requirements.
- Reading one function suffices to understand **why a learner is or is not eligible** under the current policy.

Writing **!(input.finalScore >= MIN_CERTIFICATE_SCORE)** intentionally preserves the negated condition of the old version for every **number** value, including **NaN**: for NaN, both versions return **LOW_SCORE**. Still, **NaN/Infinity** data must be rejected at the input boundary per the assumed contract. Switching to **input.finalScore < 70** would cause the two versions to behave differently on **NaN**; this illustrates why even syntactic simplification requires understanding edge conditions.

### 4.5. Practical Cost Comparison

| Criterion | Before | After |
| --- | --- | --- |
| **Trace path** | Factory → registry → engine → rule. | One policy function with named conditions. |
| **Use cases** | One policy named **default**. | Still one confirmed policy. |
| **Rejection reason order** | By rule array order. | By guard-clause order, unchanged. |
| **Testability** | Must construct engine/registry or individual rules. | Call pure function directly; still tests the entire policy. |
| **Future substitutability** | Many pre-built extensions, no consumers. | No extension built yet; extractable when real variants appear. |
| **Reading and config cost** | Many names/layers and string keys. | Few concepts, no unused config keys. |

This is a **conditional comparison**: if investigation reveals external plugins registering rules, the second approach **is not equivalent in extensibility contract**. In that case, you cannot conclude the registry is redundant solely from direct call examples.

## 5. Before and After Testing: Preserving Confirmed Behavior

Simplifying does not mean rewriting the policy. Lock down critical outcomes, including cases where multiple conditions fail simultaneously.

### 5.1. Test Matrix

| Scenario | Data Changed from Valid Case | Expected Result |
| --- | --- | --- |
| **Eligible right at threshold** | ACTIVE, all lessons, finalScore = 70. | **eligible: true**. |
| **Above threshold** | finalScore = 95. | **eligible: true**. |
| **Below threshold** | finalScore = 69. | **LOW_SCORE**. |
| **Missing required lesson** | Completed only lesson A out of A/B. | **MISSING_REQUIRED_LESSON**. |
| **Suspended account** | SUSPENDED, other fields valid. | **NOT_ACTIVE**. |
| **Multiple failing conditions** | SUSPENDED, missing lessons, score = 20. | **NOT_ACTIVE** due to precedence order. |
| **Duplicate completed lessons** | completed = [A, A, B]. | **eligible: true** if other conditions pass. |
| **Missing lesson and low score** | ACTIVE, missing B, score = 20. | **MISSING_REQUIRED_LESSON** before LOW_SCORE. |

### 5.2. Jest/Vitest Example

The test snippet below assumes the types and functions from section 4 are in the same module or imported:

~~~typescript
describe("certificate eligibility simplification", () => {
  const valid: EnrollmentSnapshot = {
    learnerStatus: "ACTIVE",
    requiredLessonIds: ["lesson-a", "lesson-b"],
    completedLessonIds: ["lesson-a", "lesson-b"],
    finalScore: 70
  };

  const cases: Array<{
    label: string;
    input: EnrollmentSnapshot;
    expected: EligibilityResult;
  }> = [
    { label: "at threshold", input: valid, expected: { eligible: true } },
    {
      label: "above threshold",
      input: { ...valid, finalScore: 95 },
      expected: { eligible: true }
    },
    {
      label: "below threshold",
      input: { ...valid, finalScore: 69 },
      expected: { eligible: false, reason: "LOW_SCORE" }
    },
    {
      label: "missing lesson",
      input: { ...valid, completedLessonIds: ["lesson-a"] },
      expected: {
        eligible: false, reason: "MISSING_REQUIRED_LESSON"
      }
    },
    {
      label: "suspended",
      input: { ...valid, learnerStatus: "SUSPENDED" },
      expected: { eligible: false, reason: "NOT_ACTIVE" }
    },
    {
      label: "failure priority: status first",
      input: {
        ...valid,
        learnerStatus: "SUSPENDED",
        completedLessonIds: [],
        finalScore: 20
      },
      expected: { eligible: false, reason: "NOT_ACTIVE" }
    },
    {
      label: "failure priority: lessons before score",
      input: {
        ...valid,
        completedLessonIds: ["lesson-a"],
        finalScore: 20
      },
      expected: {
        eligible: false, reason: "MISSING_REQUIRED_LESSON"
      }
    },
    {
      label: "duplicate completion records",
      input: {
        ...valid,
        completedLessonIds: ["lesson-a", "lesson-a", "lesson-b"]
      },
      expected: { eligible: true }
    }
  ];

  it.each(cases)("$label", ({ input, expected }) => {
    expect(buildDefaultEligibilityEngine().evaluate(input))
      .toEqual(expected);
    expect(evaluateCertificateEligibility(input))
      .toEqual(expected);
  });
});
~~~

The test verifies both **before/after equivalence** and **expected outputs from the policy**. Using only **expect(after).toEqual(before)** could prove two approaches wrong together if the original behavior violated requirements.

### 5.3. What Tests Do Not Prove About Architecture

- The test suite above does not prove no plugins register rules at runtime.
- It does not prove the API/public contract of **CertificatePolicyFactory** has no external-repo consumers.
- It does not test certificate persistence/reissuance, concurrency, or rule-evaluation timestamps; those are outside the illustrative calculation.
- It does not guarantee validation of external data: a type-cast object could carry negative scores, infinite numbers, or an empty required-lessons list.
- It does not prove "we will never need another policy later." It only protects **existing cases**.

In a real system, add tests and contract verification at all relevant boundaries. **YAGNI is no excuse for dropping validation, testing, or needed transactions.**

## 6. Before Deleting Generalized Layers: Verify Callers and Boundaries

A **RuleRegistry** class may look redundant in an illustrative lesson, yet still must be investigated before deletion in a real codebase.

### 6.1. User List Is Not Limited to Direct Calls

| Possible Usage Site | Examples to Search For | Risk If Deleted Without Checking |
| --- | --- | --- |
| **Callers in module** | Engine builders, controllers, services. | Compile errors or altered return reasons. |
| **Dependency injection** | Interface bindings, provider scopes, framework factories. | Runtime resolution failures or lost lifecycles. |
| **Plugins/registries** | Partners registering new rules, manifests, module loaders. | Losing a committed extension point. |
| **Configuration** | Policy names in config, feature flags selecting policies. | Execution path no longer exists after deployment. |
| **Inheritance/overrides** | Custom rule/engine subclasses outside the codebase. | Breaking change in extension API. |
| **Tests** | Fake rules, per-rule failure tests, contract tests. | Losing dependency isolation or useful test coverage. |
| **Codegen/build** | Generated code, registrations, public exports. | Subsequent build breaks after codegen, or old artifacts become incompatible. |
| **External-repo consumers** | SDKs, partner integrations, other systems calling the factory. | Broken API even when internal search finds no users. |

**Conclusions must state the exact scope:** "No consumers found in the two inspected packages" differs from "nobody uses this anywhere in the system."

### 6.2. An Extension Point Worth Keeping Even with One Implementation

For example:

~~~typescript
interface Clock {
  now(): Date;
}

class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}
~~~

A **Clock** interface may have only one production implementation while tests need a fake to verify certificate expiration windows. That is a **substitution seam for an impure time source**, not premature generalization merely because implementation count equals one.

Similarly, repository or payment-gateway interfaces isolate databases/SDKs so application logic stays unaware of I/O details. Removing such valuable boundaries can introduce **Feature Envy**, vendor lock-in, or **Shotgun Surgery**.

### 6.3. Do Not Conflate "Removing the Framework" with "Dropping Responsibility"

In the example, we can remove **registry/factory/engine** because there is no actual policy selection. However, **the three business conditions, output shape, check order, and tests** must remain intact. Deleting those classes and scattering the rules across controller, email, and batch job in three places merely trades Speculative Generality for **Duplicate Code/Shotgun Surgery**.

One pure policy function in a responsible module is simplification; **copying rules into callers** is not sustainable simplification.

## 7. Do Not Overbuild the Future, Yet Leave Reasonable Change Paths

**YAGNI** does not require code to be unextendable. A simple design can still keep clear seams:

~~~text
Controller / Application Service
           |
           v
evaluateCertificateEligibility(snapshot)
           |
           v
      EligibilityResult
~~~

Callers depend on **clearly named inputs and outputs**, not on the details of the three conditions. When a real variant appears, we can:

1. Keep the old function as the **default policy** if it has consumers or historical data.
2. Add a new policy for programs with different rules; test each policy and selection logic.
3. Introduce Strategy/registry only when **multiple real policies need selection or dynamic loading**.
4. Determine who selects the policy: enrollment, course version, market, tenant, or configuration at issuance time?
5. Protect historical issued certificates if requirements need policy snapshots/versions.

### 7.1. Inflection Point When a Second Variant Truly Arrives

Suppose a **confirmed** new requirement arrives: Program A requires all lessons and score >= 70; Program B requires all lessons and score >= 85. Both are active.

A small first step can pass **the threshold belonging to an explicitly selected policy**:

~~~typescript
type CertificateProgram = "A" | "B";

const MIN_SCORE_BY_PROGRAM: Record<CertificateProgram, number> = {
  A: 70,
  B: 85
};

function minimumCertificateScore(
  program: CertificateProgram
): number {
  return MIN_SCORE_BY_PROGRAM[program];
}
~~~

This is **only a data difference**, not necessarily needing a full Strategy/Rule Engine. The policy function can be extended to take **program** or **minScore** from a validated policy context; program selection and thresholds must be tested.

If Program B adds a practical assessment and Program C uses partner-registered rules, policy abstraction **may** provide greater value then. Before choosing, analyze stable commonalities and real differences; do not add **20 boolean flags** to one function just to avoid classes.

### 7.2. When Variants Increase Without Needing a Rule Engine

~~~typescript
type CertificatePolicy = Readonly<{
  minimumScore: number;
  requireAllLessons: boolean;
}>;
~~~

A small configuration record may suffice **if** every program differs only in these two values and usage is confirmed. Yet if flags permit invalid combinations or programs make fundamentally different decisions, a Strategy/policy object can be clearer.

**The abstraction threshold is not "once N requirements exist"**; it depends on **the shape of change**, invariants, and the cost of coordinating those variants.

### 7.3. Rule Versioning and Historical Data

A certificate already issued under an old policy version should not necessarily be recalculated against current configuration. If the product requires traceability, storing **policyVersion**, finalized results, or evaluation evidence at issuance time may be necessary.

This is a **confirmed data and consistency requirement**, not an excuse to build a registry when only one policy exists. Conversely, when real historical constraints exist, omitting versioning in the name of KISS is wrong.

## 8. Small Changes Often Suffice to Reduce Premature Generalization

| Symptom | Potentially Appropriate Change | Conditions and Risks |
| --- | --- | --- |
| A factory only returns one fixed constructor. | **Inline Factory** or instantiate at composition root. | Config/plugins/lifecycle and factory consumers checked. |
| A registry always registers a fixed rule list. | Call policy function directly or use a clear fixed list. | No dynamic registration, extension contract, or runtime variants. |
| A wrapper merely forwards calls. | **Remove Middle Man**. | Wrapper carries no API, transaction, instrumentation, validation, or compatibility duty. |
| A class has a few pure methods and owns no state/invariants. | Convert to named **module functions**. | Does not expose domain details or break public consumers. |
| Obscure generic utility used by only one data type. | Use concrete domain-meaningful types. | No real shared use cases requiring generics. |
| Parameter object with dozens of "for later" fields. | Narrow to actual use-case inputs. | Does not break serialization/public contracts. |
| Feature flag never enabled, with no owner. | Verify and delete dead-code branch. | Does not affect rollouts, tenants, migrations, or external-repo configs. |
| Valuable abstraction with a vague name. | **Rename**, clarify interface and ownership. | Does not necessarily require deleting the abstraction. |
| Large class holding multiple real responsibilities. | **Extract Method/Class** along verified boundaries. | Do not lump everything together out of reaction against "too many classes." |

**Simplicity does not mean eliminating every class.** A small **Money** value object can enforce currency units and prevent mismatched additions, and a thin adapter can hide a vendor SDK. Removing them just to cut file counts can make a design harder to maintain.

## 9. Simplification Must Preserve Contracts and Behavior

When inspecting over-generalized code, several decisions must be **separated from simplification**:

### 9.1. Do Not Change Business Rules in the Same Step

For example, the old policy prioritizes **NOT_ACTIVE** before **LOW_SCORE**. If while merging rules into one function a developer checks score first, a suspended learner with a low score receives a different reason. Although both are ineligible, observable behavior changed.

Write characterization tests per path first, then refactor structure; changing error-priority order must be a separate business decision.

### 9.2. Do Not Turn Invalid Input into Valid or Vice Versa

In JavaScript, **score >= 70** evaluates to false for **NaN**. Rewriting it as **score < 70** to return failure lets NaN slip past and potentially pass. Conversely, adding strict validation while deleting a registry can reject legacy data.

The solution is confirming the input contract and writing boundary tests. If legacy validation was missing, fix it as an **intentional behavioral change**, never quietly calling it "non-functional refactoring."

### 9.3. Do Not Drop Transactions, Retries, and I/O Boundaries

Suppose an application service has only 20 lines orchestrating **saveCertificate → publishEvent**, yet the framework attaches a transaction or outbox at that layer. It may look like a Middle Man, but deleting it impacts ordering, consistency, and retry behavior.

**Merging classes does not automatically preserve atomicity.** Required partial-failure handling, concurrency, idempotency, and retry policies must stay at appropriate boundaries.

### 9.4. Do Not Break Public Contracts Without Migration

If **EligibilityEngine** is exported to partners or plugins implement **EligibilityRule**, deleting it is a **breaking change** for them even if internal tests stay green. Keep a compatibility shim, deprecate, and release under versioning policy while internals use the new simpler path.

### 9.5. Do Not Replace Abstraction with Duplication

A multi-layer rule engine may be redundant, yet the single **evaluateCertificateEligibility** function should remain **the source of the decision**. If controller, email, and job each write the three conditions themselves, changing thresholds spreads across files and causes inconsistent bugs.

**Good simplification shortens the path to the decision without scattering the decision itself.**

## 10. Diagnostic Method with Evidence and Metrics

### 10.1. Map of Responsibilities and Change Sites

For each class or interface suspected of premature generalization, record:

| Component | Owns Distinct Decision? | Confirmed Users? | Real Reason to Change? | Can Simplify? |
| --- | --- | --- | --- | --- |
| **ActiveLearnerRule** | One status check. | Only default engine in example. | Account policy change. | Can move into policy function. |
| **AllRequiredLessonsRule** | One lesson-coverage check. | Only default engine. | Required-lessons rule change. | Can move into policy function. |
| **MinimumScoreRule** | Compares score to threshold. | Only default engine. | Score-rule change. | Can move into policy function. |
| **EligibilityRuleRegistry** | Only looks up factory by key. | Only engine builder. | No confirmed plugins/dynamic registration. | Removal candidate. |
| **CertificatePolicyFactory** | Only accepts **default**. | Only policy initialization site. | No other policies yet. | Removal candidate. |
| **evaluateCertificateEligibility** | Decides eligibility and reason order. | Certificate-check use case. | Confirmed certificate rule changes. | Keep as decision source. |

This table is for a **hypothetical problem**, not evidence about your codebase. In a real project, every **"used by only one caller"** cell must be backed by search scope and concrete contracts.

### 10.2. Supporting Metrics

| Metric / Evidence | Can Help Reveal | Cannot Conclude Alone |
| --- | --- | --- |
| **Classes and delegation layers** | Reading paths traversing many files without adding decisions. | Every layer is redundant; necessary boundaries may exist. |
| **LOC, method count, implementation count** | Very small abstractions or lack of diverse implementations. | A short class or single implementation is wrong. |
| **Fan-in/fan-out** | Impact on callers and dependencies when dropping middle layers. | Full coverage of consumers via DI, reflection, or public APIs. |
| **DI bindings, registry keys, config flags** | Configuration and initialization surface needing comprehension. | All flags are unused or safe to delete. |
| **Churn/co-change from PRs** | Layers forced to change together just to pass a new parameter. | Co-change always means bad design; major releases also co-change. |
| **Coverage and contract tests** | Execution paths and contracts already verified. | Green tests prove no external-repo consumers exist. |
| **Time to implement a requirement** | Before/after cost of locating edit sites and running tests. | A single measurement depends on author skill and task difficulty. |
| **Config/extension errors** | Hard-to-trace behavior, wrong keys, missing rules, or wrong transform order. | Every bug stems from generalization rather than validation or config governance. |

### 10.3. Comparing on the Same Requirement, Not Diagram Shapes

Use the scenario **"raise score threshold from 70 to 75 for the current policy"**:

- Before: the author must find where the threshold is created in the registry, which rule is registered, which policyName is selected, and in what order the engine invokes rules.
- After: the author locates **MIN_CERTIFICATE_SCORE** in the policy function, checks boundary tests **74/75**, and verifies effective-date rules.
- In both: if historical issued certificates must follow the old policy, versioning/snapshots must be handled per requirements rather than editing a constant and recalculating everything.

When a real change becomes more localized and easier to verify **without losing contracts**, that is evidence of design improvement. Shrinking from six classes to one function is a side effect, not a goal in itself.

## 11. Step-by-Step Refactoring Process

### Step 1 — State the Current Use Case Clearly

Record **inputs, outputs, conditions, failure reasons, consumers, and side effects**. For certification, confirm there is only one default policy and three ordered conditions. If multiple policies or tenants are still suspected, mark as **unverified** rather than concluding prematurely.

### Step 2 — Trace the Path of a Decision

Follow from caller to the line executing the rule. Mark which layer **decides**, which only **selects**, and which only **forwards**. Check whether selection points actually serve more than one option.

### Step 3 — Find Hidden Consumers and Extension Points

Scan imports, DI, config, plugins, reflection, public APIs, test fakes, artifacts, and external-repo consumers where applicable. Mark **checked, not applicable, unknown**. Never remove a public extension point before resolving compatibility.

### Step 4 — Place Tests Protecting Behavior

Test expected outputs, error ordering, threshold boundaries, and abnormal inputs covered by the contract. With I/O, test transactions, retries, error mapping, and lifecycles. Change an architectural element only after corresponding verification is in place.

### Step 5 — Extract a Simple, Named Core

Create a cohesive function or component for the real decision. Keep inputs/outputs clear without pulling I/O into the pure core. In the example, create **evaluateCertificateEligibility** with guard clauses and a domain-named threshold constant.

### Step 6 — Migrate Callers by Group

First switch internal callers; run tests and builds within allowed scope. The old factory can temporarily delegate to the new function during migration as long as behavioral boundaries stay identical. Do not keep two competing rule sets updated independently.

### Step 7 — Remove Valueless Abstractions

Once all callers, DI/configs, and supported consumers are handled, remove registries/factories/wrappers that no longer hold responsibilities. For public APIs, use deprecation and versioning policies instead of immediate deletion.

### Step 8 — Re-measure and Specify Future Abstraction Triggers

Evaluate a real requirement before and after. Record triggers for future extensibility: e.g., **two active policies with logic differences**, **a plugin contract**, or **swapping I/O providers independently**. Do not build frameworks upfront for all three scenarios if none are present.

## 12. Comparison Scenarios: When to Simplify, When to Keep Structure

### Scenario A — Registry for One Export Format

An app only exports CSV, yet has **ExporterFactory**, **ExporterRegistry**, **ExporterStrategy**, and three flags for unapproved PDF/XLSX formats.

**Assessment:** If there are no plugins, external contracts, or other active formats, an **exportReportCsv** function/module with clear inputs/outputs can be simpler. Still preserve **CSV escaping rules, input validation, and encoding tests**; removing generic layers never permits dropping data safety.

**Extension trigger:** when XLSX export is genuinely approved, examine whether both formats share a report model; adding a separate function may come before needing a registry.

### Scenario B — PaymentGateway Interface with One Implementation

The payment use case connects to only one SDK today and the **PaymentGateway** interface is tiny. Tests need a fake to simulate timeouts, failures, and duplicate requests.

**Assessment:** The gateway boundary **has immediate value** by isolating I/O and enabling behavioral testing. Do not label it premature generalization just because there is no second provider yet. Surrounding factories/registries can still be simplified if provider selection is unneeded.

### Scenario C — Ten Flags in One "All-Purpose" Function

A function **process(..., enableA, enableB, preferNewRule, allowLegacy, retryMode, ...)** emerged to replace multiple classes, even though only two flag combinations are used.

**Assessment:** Over-generalization does not reside solely in class count; an **over-generalized function** also creates invalid states and hard-to-test paths. Replace with two clearly named use cases, an appropriate parameter object, or explicit selection policies; keep only options with contracts.

### Scenario D — Two CSV Exports Partially Overlapping Yet Having Different Responsibilities

Grade reports and transaction reports both emit CSV. Someone wants to build **UniversalReportEngine** for both because their row-formatting loops look similar.

**Assessment:** You can share a **CSV escaper** if they share the exact technical rule; do not automatically merge the **report models** and data policies of two domains. DRY applies to genuinely shared knowledge, not every syntactic similarity.

### Scenario E — Certificate Policy Changing by Effective Date

Starting on a published date, learners enrolled earlier keep threshold 70, while new enrollees use 80. Historical certificate outcomes must remain reproducible.

**Assessment:** This is a real **version and effective-date** requirement. Confirm which event determines version (enrollment date, study date, or evaluation date), persist sufficient audit data, and test boundary dates. A single constant will not suffice; a policy version object or effective-date table may fit. A plugin registry is still unnecessary if there are only two time-based policies.

### Scenario F — Callback for Partner Plugins

The product signed a contract allowing partners to register a certificate validator. The internal repo currently has one default validator; partner plugins are developed in separate repos.

**Assessment:** The extension point is a **contract with independent consumers**, not speculation. Do not delete the interface/registry because only one internal implementation appears; maintain contract tests, versioning, and plugin loading. Naming/API details may be reviewed, yet compatibility commitments must stand.

### Scenario G — Small Class Protecting Invariants

**Money** has a constructor/factory checking currency and integer bounds, and an add method accepting only matching currencies. It is a few dozen lines long.

**Assessment:** The class carries clear domain value. Replacing it with raw numbers just to cut class count invites Primitive Obsession and currency-mismatch bugs. YAGNI does not reject active invariants.

### Scenario H — Factory Delegating While Holding Operational Behavior

**ClientFactory** builds HTTP clients with timeouts, proxies, certificates, retries, and telemetry configured per environment.

**Assessment:** Client creation carries **configuration and lifecycle responsibilities**. Do not remove it merely because the factory returns one concrete implementation today. To simplify, prove configuration is applied equivalently elsewhere with appropriate startup and error-handling tests.

### Scenario I — "Generalizing" to Dodge a Long Method

A 120-line method was sliced into **15 Strategies**, each containing one assignment and invoked by a registry in fixed order. The real logic remains a single linear procedure.

**Assessment:** Cognitive load may merely have shifted from Long Method to Speculative Generality and Middle Man. Re-examine domain-named stages, temporary variables, side effects, and invariants; a few pure helpers may suffice without a registry.

## 13. Self-Check Exercises

### Exercise 1 — One Interface, One Implementation

**ReportExporter** has an interface and **CsvExporter**. Only one format is confirmed, with no plugins, no I/O mocks, no public API, and no provider selection.

**Question:** Should both factory and registry be kept?

**Hint:** No value is evident from implementation selection; a CSV module/function with a clear API can suffice. Format, encoding, and content tests remain necessary. Check callers/configs before removing each layer.

### Exercise 2 — Not Every Single-Implementation Interface Is Redundant

A **Clock** interface has only **SystemClock** in production, yet unit tests need **FakeClock** to test a 24-hour expiration window.

**Question:** Should **new Date()** be inlined into use cases?

**Hint:** Not if it makes testing hard, couples to wall-clock time, and obscures boundaries. Keep the interface or inject a time function; preserve the useful substitution seam.

### Exercise 3 — Changing Rule Order While Merging

The old engine checks **NOT_ACTIVE → MISSING_REQUIRED_LESSON → LOW_SCORE**. The new function checks **LOW_SCORE** first to be shorter.

**Question:** Is this behavior-preserving refactoring?

**Hint:** Not for inputs failing multiple conditions. A different returned reason is observable behavior. Test a suspended learner who also misses lessons and has a low score; preserve priority order unless a requirement changes it.

### Exercise 4 — Second Variant Already Approved

Two active certification programs differ only in score thresholds 70 and 85. The team proposes a rule engine dynamically loading 30 rule types.

**Question:** What is a reasonable first level of abstraction?

**Hint:** A policy context or lookup table of thresholds by program can suffice if only data differs. Test program selection, score boundaries, and effective rules. Introduce registry/Strategy when behavioral differences or extensions are proven, not just for two numbers.

### Exercise 5 — Ten Flags for Supporting the Future

A function has flags **useNewProvider**, **allowThirdParty**, **enableCertificateV3**. No config enables them; tickets are unapproved.

**Question:** Can they be deleted immediately?

**Hint:** They are candidates for premature generalization, yet you must scan deploy configs, feature rollouts, tenants, tests, callers, and external-repo consumers. Once confirmed there are no active paths or commitments, remove the flags/dead branches with regression tests.

### Exercise 6 — Registry Kept Due to Contract

The internal repo has only one **EligibilityRule**, yet plugin documentation was provided to partners so they can register custom rules.

**Question:** Does internal "Find Usages" showing one rule prove the registry is redundant?

**Hint:** No. Consumers exist outside the repo and the extension contract is confirmed. Check plugin manifests, contract tests, versioning, and partner teams before changing or deleting APIs.

### Exercise 7 — Same Syntax, Not Same Policy

VIP discount and service fee are both 10%. The team builds **UniversalPercentageRuleEngine** to share them.

**Question:** Is this DRY?

**Hint:** The two rules can change independently and belong to different owners. Share only genuinely common technical math, not values/policies merely because both equal 0.1.

### Exercise 8 — Simplifying Breaks Historical Snapshots

The team removes **CertificatePolicyVersion** because currently only threshold 70 exists, replacing it with the current constant. A year later, reprinting old certificates must reflect the standard active at issuance.

**Question:** When is versioning a real requirement?

**Hint:** If contracts already require audits/reissues to preserve policy at issuance time, version/snapshot is part of the data needing immediate protection. If unrequested and purely speculative, weigh deferral costs rather than building a full engine by intuition.

### Exercise 9 — Removing a Class Causes Logic Duplication

A two-method **DiscountPolicy** is replaced by inline conditionals written directly in controller, email, and batch job.

**Question:** Has this been simplified?

**Hint:** Each caller may look short, yet the shared source of truth is lost, raising Duplicate Code and Shotgun Surgery risks. Keep one pure named function/policy and have consumers consume its result instead of duplicating conditions.

### Exercise 10 — Evaluating a Refactoring

Before refactoring there were 12 classes; afterward 3 remain. Unit tests pass, yet DI bindings fail to resolve in staging and latency metrics disappear.

**Question:** Can success be declared based solely on fewer classes and green unit tests?

**Hint:** No. Runtime wiring, instrumentation, contracts, and side effects must be verified. Reducing layers does not automatically preserve operational behavior, especially when responsibilities live in decorators/proxies.

## 14. Simplification Decision Note Template for Code Review

| Item | Evidence to Record |
| --- | --- |
| **Confirmed use cases** | Who uses it, inputs/outputs, acceptance criteria, edge cases, current state. |
| **Premature generalization hypothesis** | Which layers are merely speculative, which keys/flags have no use cases? |
| **Decision map** | Where is policy truly defined, and where is it merely forwarded or selected? |
| **Callers and extensions** | How were direct calls, DI, config, plugins, framework hooks, public APIs, test fakes, and external consumers checked? |
| **Critical boundaries** | Invariants, I/O, transactions, retries, test seams, schemas/versions, or compatibility. |
| **Simplest option** | Function, module, policy object, small factory, keeping interface, or removing Middle Man? |
| **Counter-evidence** | Are there real variants, public contracts, or independent change histories favoring keeping the abstraction? |
| **Behavior protection** | Which outputs, error orders, threshold boundaries, bad inputs, historical data, and side effects need tests? |
| **Migration scope** | Which callers migrated, which configs changed, and what shims/deprecations remain? |
| **Success criteria** | Fewer places to reason about, single decision source, no spread coupling, and intact contracts. |
| **Trigger for future extension** | Which approved variant or change cost would justify adding abstraction later? |

## Key Takeaways

- **Premature Generalization** is not every abstraction: it is generality built **before sufficient confirmed needs exist**, raising comprehension and change costs.
- **Start from real use cases**, verifying inputs/outputs, rules, callers, extension points, and change owners. Do not design frameworks for "every possible scenario."
- **Single-method interfaces or small classes can still hold value** when protecting test seams, invariants, integration contracts, or public APIs.
- **Simplification must preserve policies and behavior**: error-reason ordering, boundary conditions, historical data, and important side effects.
- **YAGNI, KISS, and DRY complement one another**: avoid speculating too far; keep structures understandable; do not duplicate the same decision across places.
- **Introduce abstractions when new evidence arrives**, not by class count. Real variants, plugin contracts, versioning needs, or change history can make a new boundary necessary.
- **Measure success by the cost of a real change**, not merely the number of deleted classes, LOC, interfaces, or indirection layers.

When facing a multi-layered design, ask: **"Which use cases compel these layers to exist?", "If we keep only what is needed, do we preserve all behavior and contracts?", "What specific future condition would warrant re-introducing an extension point?"** That is evidence-based simplification, rather than mechanically deleting patterns or preserving complexity out of fear of future changes.
