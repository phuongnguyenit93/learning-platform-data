# Building Shared Examples to Align Team Understanding

During a review session, two developers inspect the same shipping fee calculation code. The first calls it a Long Method because it has many branches; the second thinks the branches accurately reflect policies by zone and service level. Another reviewer suggests using Strategy, without showing whether variants change independently or share one contract. The discussion drags on because each person is applying a different implicit standard.

A **shared example** helps the team align on how to observe, hypothesize, verify, and document decisions. Instead of only studying abstract code smell definitions, the team analyzes a concrete case together—from business context to callers, tests, metrics, and refactoring options. Shared examples build a consistent review vocabulary without turning it into rigid rules forced onto every module.

This lesson belongs to the **Review and Maintenance** chapter of the Code Smell module. We will learn how to choose representative examples, write context and evidence, compare interpretations, build diagnostic walkthroughs, align on refactoring criteria, and maintain an example library over time. The goal is for reviewers to explain why a piece of code deserves changing, needs more evidence, or should stay as-is.

**A shared example is not a "bad" snippet for everyone to imitate fixing with one template.** It is a learning case with context, evidence, alternative explanations, tests, and rationale-backed decisions. The same code structure can be reasonable in one domain and risky in another.

## Learning Objectives

After this lesson, you can:

1. Select a realistic scenario representing a code smell worth discussing.
2. Write clear context, behavior contracts, observations, and hypotheses.
3. Separate evidence from opinions and identify unknowns.
4. Use a consistent checklist to compare diagnostic interpretations.
5. Evaluate multiple refactoring options and trade-offs.
6. Create before/after examples with tests proving behavior preservation.
7. Run review calibrations and update examples as the system evolves.

## 1. Why Does a Team Need Shared Examples?

Textbook definitions are short: Long Method is a method that is too long or does too much; Large Class holds too many responsibilities; Duplicate Code is repeated logic; Feature Envy is a method using another object's data heavily; Shotgun Surgery is one change forcing edits in many places.

Yet when reviewing real code, questions are harder:

- Is a method long due to multiple responsibilities or a sequential multi-step workflow?
- Do two similar snippets share the same semantics and owner?
- Does a method access many fields of another object due to misplaced behavior or because it orchestrates a use case?
- Do multiple files change together due to coupling or because a feature naturally spans layers?
- Does splitting a class clarify ownership or merely add indirection?
- Do high metrics correlate with defects, churn, or test difficulty?

Shared examples focus the team on the same set of facts and let them debate using the same standard.

### 1.1. Examples Must Preserve Context

A 10-line snippet fails to tell you:

- Who calls the method;
- Where data comes from;
- Who owns the business rules;
- What errors and side effects mean;
- How behavior is tested;
- Which changes occur frequently;
- Which contracts external consumers depend on.

Without context, teams easily jump to conclusions from code appearance alone.

### 1.2. A Shared Example Is Not a "Golden Design" for Every Project

One example refactored to Strategy does not mean every conditional needs Strategy. One Extract Class example does not mean every large class must be split. Document applicability conditions as well as cases where the technique does not fit.

## 2. Selecting a Scenario with Learning Value

A good example usually has:

- A problem concrete enough to read in one review session;
- Enough business context to understand behavior;
- At least one debatable smell hypothesis;
- Tests or data for verification;
- More than one reasonable option;
- Clear trade-offs;
- A scope small enough to show before/after.

You do not need to pick the module with the worst metrics. Pick cases that teach reasoning.

### 2.1. Prefer Scenarios That Actually Occurred

Examples from recent bug fixes, pull requests, or refactorings provide better evidence than contrived snippets. However, scrub sensitive details and avoid placing secrets, real customer data, or unnecessary internal content into training docs.

### 2.2. One Example Should Teach One Core Decision

A single class might contain Long Method, Duplicate Code, Primitive Obsession, and dependency cycles. Do not try to solve all of them in one case. Pick one central question, for example:

> Are the shipping fee branches multiple independent policies, or a single conditional rule?

Related smells can be noted without diluting the learning objective.

## 3. Framework for Describing a Shared Example

Use a consistent structure:

| Section | What to Record |
| --- | --- |
| Context | Domain, users, workflow, and constraints |
| Behavior contract | Inputs, outputs, invariants, errors, and side effects |
| Code excerpt | Minimal code snippet with sufficient context |
| Observation | Directly observable facts |
| Hypothesis | Suspected smell or risk |
| Evidence | Callers, tests, history, metrics, incidents |
| Alternatives | Other explanations that could be true |
| Decision | Keep, monitor, refactor, or accept |
| Trade-offs | Benefits, costs, and risks |
| Verification | Tests and post-change checks |
| Follow-up | Owner, trigger, and review date |

### 3.1. Separating Observation from Hypothesis

Observation:

> `calculateFee` has 11 branches and was modified in 9 PRs over the past three months.

Hypothesis:

> The method may be combining policies that change independently by region, service level, and promotion program.

Evidence to gather:

> Did those PRs modify it for independent requirements? Do the branches share data and invariants? Must tests change together?

Do not write hypotheses as if already confirmed.

### 3.2. Describe the Contract Before Debating Structure

Record behaviors to preserve, for example:

- Inputs include weight, destination zone, and service level;
- Weight must be positive;
- Fee is calculated per published rate table;
- Remote zones incur a surcharge;
- Express service incurs a surcharge;
- Invalid input errors return per contract.

If the team does not agree on the contract, debates over Extract Method versus Strategy lack a foundation.

## 4. Running Example: Calculating Shipping Fees

Assume an e-commerce application has these rules:

- Weight must be greater than 0;
- Base fee scales with weight;
- Remote zones carry a surcharge;
- Express service carries a surcharge;
- Certain customers qualify for free shipping;
- Result must be non-negative.

Current code:

~~~typescript
type ShippingInput = {
  weightKg: number;
  zone: "LOCAL" | "REMOTE";
  express: boolean;
  freeShippingEligible: boolean;
};

function calculateShippingFee(input: ShippingInput): number {
  if (input.weightKg <= 0) {
    throw new Error("INVALID_WEIGHT");
  }

  let fee = input.weightKg * 5000;

  if (input.zone === "REMOTE") {
    fee += 20000;
  }

  if (input.express) {
    fee += 15000;
  }

  if (input.freeShippingEligible) {
    fee = 0;
  }

  return fee;
}
~~~

### 4.1. Observation

- The method has multiple conditional decisions.
- Rules involve weight, zone, express, and eligibility.
- The method produces a single output: shipping fee.
- Callers, change history, and tests are not yet known.

### 4.2. Debatable Hypotheses

- H1: This is one pricing policy with related conditions; the method may still be cohesive.
- H2: Surcharges have independent owners and change lifecycles; splitting policies may be needed.
- H3: Eligibility logic belongs to another domain service and behavior is misplaced.
- H4: The code is small enough; the real gap is missing tests or unclear rule naming.

Do not conclude Long Method just because there are several `if` statements.

### 4.3. Evidence to Add

- Which callers invoke `calculateShippingFee`?
- Do zone and express rules change in separate PRs?
- Does eligibility share an owner with the rate table?
- Are all important combinations tested?
- Are there cases where shipping is free yet surcharges must still be recorded before discounting?
- Is the fee serialized/persisted with explicit units and currency?

## 5. Reading Code Together with One Checklist

During calibration, every reviewer answers the same questions:

1. Does the method have one clear business goal?
2. Do the branches share the same reason to change?
3. Do the variables/fields used share the same owner?
4. Must callers know internal rules to call the method?
5. Are there untested behaviors or invariants?
6. Is there evidence of churn, defects, or co-change?
7. Are there external contracts or persistence boundaries?
8. Which refactor option clarifies ownership with minimal coupling?

Reviewers need not pick the same technique right away. They first need consensus on evidence and the problem.

### 5.1. Qualitative Evidence Ratings

You can record:

- Unclear: missing callers/history/tests.
- Plausible: multiple sources suggest the same issue, yet alternatives remain.
- Confirmed: contracts, code, and history align; primary alternatives ruled out.
- Refuted: evidence shows the hypothesis does not hold.

This is a communication aid, not an objective score.

## 6. Comparing Refactoring Options

For the shipping example, multiple options exist:

| Option | When Appropriate | Trade-Offs |
| --- | --- | --- |
| Keep method, improve names and tests | Single cohesive policy, small logic | Method still holds branches, yet becomes clearer |
| Extract Method | Distinct named steps/decisions | Can increase indirection if extracted mechanically |
| Extract policy object | Rules have separate owners/lifecycles | Adds abstractions and wiring |
| Strategy | Multiple interchangeable algorithms sharing one contract | Heavy if only a few stable conditions exist |
| Move Method | Behavior mostly uses another object's data | Must verify ownership and dependencies |
| Decision table | Many rule combinations needing review | Must control precedence and completeness |

### 6.1. Option A: Keep One Cohesive Policy

If every rule belongs to one rate table managed by the same team/domain owner, keep the method and clarify names:

~~~typescript
function calculateShippingFee(input: ShippingInput): number {
  validateShippingInput(input);

  const baseFee = calculateBaseFee(input.weightKg);
  const zoneSurcharge = calculateZoneSurcharge(input.zone);
  const expressSurcharge = calculateExpressSurcharge(input.express);

  if (input.freeShippingEligible) {
    return 0;
  }

  return baseFee + zoneSurcharge + expressSurcharge;
}
~~~

This is conceptual Extract Method. Do not create separate classes per surcharge if they lack independent lifecycles or owners.

### 6.2. Option B: Separate Policies When Owners Differ

If eligibility is managed by the loyalty team while zone/express belong to shipping policy, separate interfaces:

~~~typescript
interface ShippingEligibility {
  isFreeShipping(input: ShippingInput): boolean;
}

interface ShippingPricingPolicy {
  calculate(input: ShippingInput): number;
}
~~~

The use case coordinates both contracts. This helps when policies genuinely change independently with separate tests/owners.

### 6.3. Option C: Strategy When Interchangeable Algorithms Exist

If each service level uses a distinct pricing algorithm, Strategy can express variants:

~~~typescript
interface ShippingRateStrategy {
  calculate(input: ShippingInput): number;
}

class StandardRate implements ShippingRateStrategy {
  calculate(input: ShippingInput): number {
    return input.weightKg * 5000;
  }
}

class ExpressRate implements ShippingRateStrategy {
  calculate(input: ShippingInput): number {
    return input.weightKg * 5000 + 15000;
  }
}
~~~

Use only when variants are alternative policies with clear contracts. If express is simply a flat surcharge, Strategy can add redundant abstraction.

## 7. Verifying with Tests

Before picking an option, write tests from the behavior contract:

~~~typescript
describe("calculateShippingFee", () => {
  it("rejects non-positive weight", () => {
    expect(() => calculateShippingFee({
      weightKg: 0,
      zone: "LOCAL",
      express: false,
      freeShippingEligible: false
    })).toThrow("INVALID_WEIGHT");
  });

  it("adds remote and express surcharges", () => {
    expect(calculateShippingFee({
      weightKg: 2,
      zone: "REMOTE",
      express: true,
      freeShippingEligible: false
    })).toBe(45000);
  });

  it("applies free shipping eligibility", () => {
    expect(calculateShippingFee({
      weightKg: 2,
      zone: "REMOTE",
      express: true,
      freeShippingEligible: true
    })).toBe(0);
  });
});
~~~

Expected values must be verified against the approved policy. This example assumes free shipping applies after surcharges; if the contract differs, tests must change accordingly.

### 7.1. Testing Critical Boundaries

- Zero and negative weights;
- Invalid zones when inputs arrive at runtime;
- Express true/false;
- Eligibility true/false;
- Rounding and currency if applicable;
- Extreme values;
- Behavior when a policy dependency fails.

You do not need every combination if equivalence classes and boundary analysis suffice.

### 7.2. Tests Should Not Lock Private Helpers

Test the final fee, invariants, and guaranteed boundary interactions. Do not spy on every internal helper just to enforce an implementation sequence.

## 8. Creating Reviewable Before/After Examples

A good case study contains:

- Before code;
- Collected evidence;
- Confirmed or refuted hypotheses;
- Chosen and rejected options;
- After code;
- Passing tests run;
- Before and after metrics/dependencies;
- Remaining limitations.

Do not just present the refactored snippet and declare it "cleaner." Reviewers need to see why that choice fits the context.

### 8.1. Explicitly State What Did Not Change

Example:

- Public function signature preserved;
- JSON response unchanged;
- Rounding and surcharge precedence unchanged;
- Invalid-weight errors keep the same contract.

This separates refactoring from behavior changes.

### 8.2. Document Trade-Offs

If separating policies adds interfaces and dependency injection, state the benefit (independent ownership and test boundaries) and the cost (more abstractions and wiring). Never hide costs just to make the chosen option look flawless.

## 9. Running a Calibration Review Session

A 45–60 minute session can follow this order:

1. Presenter introduces context and contract.
2. Everyone reads observations before proposing solutions.
3. Group lists two or three hypotheses.
4. Search for evidence and alternative explanations.
5. Select one option or note unknowns needing verification.
6. Compare trade-offs and the test plan.
7. Record decision, owner, and review trigger.

### 9.1. Do Not Turn Calibration into a Terminology Contest

The goal is not who names the smell fastest. A reviewer might disagree that something is Large Class yet still spot that ownership and change coupling are causing trouble.

Keep discussions centered on behavior, evidence, and impact.

### 9.2. Facilitators Ask Neutral Questions

- What in the code led you to think that?
- What evidence supports the hypothesis?
- Is there an alternative explanation?
- Without refactoring, what is the concrete risk?
- Which test could distinguish the two interpretations?
- What is the smallest step to verify?

Avoid steering the group toward a pre-selected technique.

## 10. Reusable Shared Example Template

Each case can be stored using this template:

~~~markdown
# Scenario Title

## Context
Domain, workflow, owner, and constraints.

## Behavior contract
Inputs, outputs, invariants, errors, and side effects.

## Observation
Observed metrics, code structure, callers, and history.

## Hypotheses
H1, H2, and alternative explanations.

## Evidence
Tests, commits, defects, dependencies, and verification data.

## Decision
Keep, monitor, refactor, or accept; state rationale.

## Options and trade-offs
Techniques considered and reasons chosen/rejected.

## Verification
Tests, checks, and behaviors to preserve.

## Outcome
Diff, post-change metrics/dependencies, remaining limitations.

## Follow-up
Owner, trigger, and revisit date.
~~~

This template keeps examples consistently structured without requiring every case to fill every metric type. Write "no data available" rather than fabricating numbers.

## 11. Maintaining the Example Library

A useful library should include:

- Cases of confirmed smells;
- Cases of refuted hypotheses;
- Cases intentionally kept as-is with rationale;
- Successful refactoring cases;
- Refactoring cases that caused regressions and lessons learned;
- Cases with multiple valid trade-offs.

### 11.1. Update When Code or Contracts Change

Examples can grow stale when APIs, domain policies, or architectures evolve. Record review dates, system versions, or reference commits. If a snippet is outdated, mark it as a historical case instead of presenting it as current guidance.

### 11.2. Never Copy Sensitive Data

Use synthetic or anonymized fixtures. Never include real tokens, secrets, real customer identifiers, personal payloads, or raw production data in team docs.

### 11.3. Measuring the Library's Value

Do not just count examples. Ask whether new reviewers explain evidence better, distinguish assumptions, and select more appropriate tests. Use post-review retrospectives to check whether debates became more focused and decisions clearer.

## 12. Common Mistakes When Building Shared Examples

- Picking snippets without domain context.
- Showing only one refactor option as if it were the sole right answer.
- Treating metrics as conclusive proof.
- Ignoring alternative explanations.
- Omitting behavior contracts or expected values.
- Turning examples into rigid checklists applied to every module.
- Storing only successful refactors while ignoring false hypotheses.
- Omitting trade-offs and abstraction costs.
- Including sensitive code or data in docs.
- Failing to update examples after contracts change.

## 13. Checklist for Reviewing a Shared Example

- Is context rich enough to understand the domain and workflow?
- Does the behavior contract cover inputs, outputs, invariants, errors, and side effects?
- Are observations separated from hypotheses?
- Is there concrete evidence along with the limits of each source?
- Are alternative explanations included?
- Is the smell confirmed or still a hypothesis?
- Was more than one reasonable option considered?
- Are trade-offs and reasons for rejecting other options clear?
- Which behaviors do tests protect?
- Do before/after code excerpts illustrate the right scope?
- Is API/data/config compatibility noted where relevant?
- Are owner, trigger, and review date clear?
- Is the example safe to share without sensitive data?

## 14. Practice Scenarios

### Scenario A — Two Reviewers Disagree on Long Method

A 75-line method calculates shipping fees with multiple branches. Reviewer A requests Extract Method; Reviewer B argues it is a single unified policy.

**Analysis guide:** Write the contract, group branches by reason to change, inspect tests and history. Meaningful helpers can be extracted without creating new classes; or the method can stay if cohesive.

### Scenario B — Duplicate Code or Two Separate Policies?

Two modules share a validation snippet, yet error messages and rules change differently.

**Analysis guide:** Compare invariants, owners, and lifecycles. If similarity is merely syntactic, a shared abstraction can create coupling. Record both alternative explanations in the case.

### Scenario C — Feature Envy in a Mapper

An `Order` method reads many `Customer` fields to build a greeting.

**Analysis guide:** Identify whether behavior belongs to `Order`, `Customer`, or presentation. If purely mapping/formatting, it may be a presentation concern; if relying on `Customer` invariants, consider Move Method or a domain method.

### Scenario D — High Churn Without Defects

A module is modified every sprint because new features are actively built there.

**Analysis guide:** Churn is an observation. Read diffs and ownership to distinguish feature growth from design coupling. Monitoring may fit better than refactoring.

### Scenario E — Refactoring Makes Metrics Look Better

The team splits a method into 12 helpers while callers and dependencies stay identical.

**Analysis guide:** Assess readability, cohesion, and testability. Do not treat reduced method length as a conclusion; shared examples should record rejected options too.

### Scenario F — Case Study Missing Expected Behavior

The document shows before/after code without tests or contracts.

**Analysis guide:** Behavior preservation cannot be proven. Add expected values, errors, and side effects before using the case as a review reference.

### Scenario G — Refactor Breaks API Serialization

A domain property is renamed and the JSON key changes along with it.

**Analysis guide:** Identify external contracts and consumers. Add DTOs/mappers or version migrations; include compatibility tests in the shared example.

### Scenario H — Hypothesis Refuted

The team suspects Large Class, yet all methods orchestrate one workflow using the same dependencies.

**Analysis guide:** Log the case as hypothesis refuted. Do not force Extract Class; improve naming, tests, or docs if that is the real need.

### Scenario I — Outdated Example

A case uses a deprecated v1 API.

**Analysis guide:** Mark as historical, update contracts/versions, or replace with a current example. Do not let stale snippets act as active guidance.

### Scenario J — Review Debates Only Smell Names

The team spends time arguing whether an issue is Divergent Change or Shotgun Surgery without aligning on risk.

**Analysis guide:** Return to the change scenario: for a concrete requirement, which files must change, why, and which behaviors can break. Smell names are descriptive tools, not the end goal.

## Conclusion

Shared examples help teams build a consistent understanding of code smells by putting everyone in front of the same context, contract, observations, and evidence. A good case lets reviewers separate hypotheses from conclusions, weigh alternative explanations, and choose refactorings by root cause rather than pattern names.

Store confirmed examples, refuted hypotheses, and intentional keep decisions with rationale. Each case should include before/after code, tests, trade-offs, compatibility notes, and a follow-up owner. Update the library as domains or contracts evolve while scrubbing sensitive data.

**Valuable alignment does not mean every reviewer always picks the same technique. It means everyone uses the same standard of evidence, understands the same behaviors to preserve, and can clearly explain their decisions.**
