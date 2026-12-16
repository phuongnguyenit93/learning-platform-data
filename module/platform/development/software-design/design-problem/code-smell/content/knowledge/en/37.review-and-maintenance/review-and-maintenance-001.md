# Integrating Code Smell Detection into Change-Goal-Driven Reviews

A pull request adds a free shipping rule for loyalty members. The new code passes existing tests, but the reviewer notices that the eligibility condition is being copied from another module. In the same diff, a large service gains three more branches and a new method accesses multiple fields of an external object. If the reviewer only checks the new requirement, maintainability risks may keep growing. If they demand refactoring the entire service inside the pull request, the scope may balloon and become hard to review.

Effective code smell review needs to be anchored to the **change goal, protected behaviors, and evidence in context**. Reviewers look for signals regarding responsibilities, coupling, duplication, and testability; then they determine which signals actually relate to the diff, what risks they carry, and whether to address them immediately or record them as separate maintenance work.

A code smell is a structural signal that can make code harder to understand or change. It does not automatically prove a bug, nor does it mean every occurrence needs refactoring. A duplicated snippet may represent two distinct business rules; a large class may contain multiple related behaviors; a long method may express a clear, linear workflow. Verification is needed via semantics, callers, owners, tests, change history, and actual risk.

This lesson belongs to the **Review and Maintenance** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to identify **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, verify them with context, tests, and metrics, and choose the appropriate refactoring technique. This lesson focuses on integrating smell detection into day-to-day reviews while keeping reviews goal-oriented, actionable, and supportive of long-term maintenance.

## 1. Reviewing by Change Goal

Before reading the code, the reviewer needs to understand what the change is trying to achieve:

- What business problem or requirement is being addressed?
- Which behaviors must change?
- Which behaviors must be preserved?
- Which module or capability owns the rule?
- Which consumers, APIs, events, or data might be affected?
- Which tests and evidence confirm the change is correct?

A short change brief provides an anchor for the review:

| Component | Example |
| --- | --- |
| **Goal** | Add free shipping policy for GOLD members |
| **New behavior** | Orders meeting the threshold from eligible customers receive free shipping |
| **Preserved behavior** | Fees for other tiers, country-based fees, error contracts |
| **Owner** | Shipping Policy module |
| **Consumer** | Checkout API, Support Tool, Order Preview |
| **Evidence** | Threshold tests, tier tests, consumer contract tests |
| **Risks to inspect** | Copied formula, nested conditions, accessing customer data from another module |

Reviewing by goal does not mean ignoring other issues. It helps reviewers distinguish:

1. Regressions caused by the current change.
2. New smells introduced or worsened by the diff.
3. Existing smells directly related to the area being modified.
4. Existing smells outside the scope, which can be recorded separately.

**Prioritize addressing issues in the diff that alter behavior incorrectly, break contracts, or significantly increase risk.** An unrelated smell can be logged as a follow-up if worth noting, instead of turning every pull request into a system-wide restructuring.

## 2. Smells Are Hypotheses to Verify

When spotting a signal, turn it into a testable question:

| Initial Signal | Verification Question |
| --- | --- |
| Long method | Are there multiple independent decisions or responsibilities? Can a business step be named? |
| Large class | Do the methods serve multiple capabilities or different reasons to change? |
| Duplicate code | Do the two snippets share the same semantics, invariants, units, and owner? |
| Feature Envy | Does the method use another object's data/behavior more than that of its owning object? |
| Shotgun Surgery | Does changing a single rule force edits across many places because policy is scattered? |
| Deep nesting | Must readers keep track of multiple layers of conditions? Would a decision table or guard clause fit? |
| Hidden dependencies | Does the method read global state, clock, config, or I/O not reflected in its contract? |

Do not conclude solely from a single metric such as line count, method count, import count, or Cyclomatic Complexity. Metrics help locate areas worth inspecting; context determines the smell and its consequences.

### 2.1. Three Layers of Evidence

**Structural evidence**

- Call graph, import graph, data access, and dependency direction.
- Number of places containing the same policy.
- Fields a method reads from other objects.
- Number of responsibilities and reasons to change within a class.

**Behavioral evidence**

- Tests showing the same rule is executed in multiple places.
- A change requiring updates across multiple callers or easily missing a branch.
- A bug appearing on one channel due to out-of-sync policies.
- Tests difficult to isolate due to hidden dependencies or state.

**Historical and organizational evidence**

- Commits showing the same requirement repeatedly modifies multiple modules.
- Reviews requiring multiple owners because responsibilities are unclear.
- Recurring bugs and hotfixes in the same code area.
- A team lacking authority to decide policy or data.

A strong signal usually has multiple types of supporting evidence. If there is only a single structural signal, phrase it as a hypothesis and ask further questions.

## 3. What to Inspect in a Diff

When reviewing a change, read the added code, removed code, and surrounding context:

1. Does the new condition duplicate logic that already exists elsewhere?
2. Does a method gain multiple steps that do not share the same reason to change?
3. Does a class take on responsibilities belonging to another module?
4. Does a method start reading excessive internal data of another object?
5. Does a policy change force edits across multiple files or modules?
6. Do the new tests protect behavior, or do they merely verify that a method was called?
7. Are dependencies and side effects passed through explicit boundaries?
8. Does the diff alter contracts or behaviors outside the target goal?

### 3.1. Inspecting New Code Alongside Adjacent Code

A piece of new code may look reasonable in isolation, yet turn out to be duplication when compared with an existing policy. Conversely, two syntactically identical snippets may carry different meanings when examining callers and domain.

For example, two places both check:

~~~ts
if (customer.active && customer.tier === "GOLD") {
  // ...
}
~~~

Identical conditions are not enough to conclude a shared helper should be created. One place might check membership program access; another might determine fee levels. Verify whether they share the same definitions of `active`, `tier`, effective timing, and owner.

### 3.2. Checking Whether the Change Increases Coupling

A new method might call repositories from multiple modules or read internal entities. That could cause a small future change to drag in many modules. Check:

- Does it import from a public package or an internal directory?
- Does the caller invoke behavior via an API or directly read/write the owner's data?
- Does the dependency introduce a cycle?
- Does the new module know persistence or framework details of another module?
- Can the need be expressed through a smaller command/query?

## 4. Integrating Each Smell into Reviews via Specific Questions

### 4.1. Long Method

**Signals:** long method, many branches, many intermediate variables, multiple abstraction levels, or multiple side effects.

**Review questions:**

- Is the method executing a clearly named workflow or multiple independent tasks?
- Does a group of lines form a business step that can be named?
- Is pure computation mixed with I/O or orchestration?
- Are several variables used only within a single phase?
- Is the execution order a behavior that must be preserved?

**Potentially suitable techniques:** Extract Function, guard clauses, Introduce Parameter Object, separating functional core from imperative shell.

**Do not demand splitting solely because line count exceeds a threshold.** A linear method with clear step names and few branches can be more readable than many one-line helpers.

### 4.2. Large Class

**Signals:** a class with many fields and methods, multiple responsibility groups, multiple reasons to change, or unrelated collaborators.

**Review questions:**

- Do all methods serve a single capability?
- Is a group of fields used only by a subset of methods?
- Are there multiple different owners or consumer groups?
- Does the class hold policy, persistence, formatting, and orchestration together?
- Does a small change force understanding multiple unrelated areas?

**Potentially suitable techniques:** Extract Class, Move Method, Extract Module, separating policy or adapter by owner.

**Do not use method count as a conclusion.** A class with many cohesive methods and one clear owner can be appropriate; a small class can still be a God Object if it coordinates everything.

### 4.3. Duplicate Code

**Signals:** the same formula, condition, or processing block maintained in multiple places.

**Review questions:**

- Do the snippets share the same semantics, input domain, and units?
- Are rounding, null handling, validation, and errors identical?
- Do they belong to the same owner and share the same reason to change?
- Does commit history show a rule repeatedly edited in multiple places?
- If one copy is updated, are the remaining copies easily missed?

**Potentially suitable techniques:** Extract Function, Move Method, Extract Module, creating a policy with a clear owner, or using a shared abstraction when semantics truly match.

**Do not merge code just because it looks alike.** Two contexts may use the same formula today while having different change policies. In that case, a shared abstraction creates wrong coupling.

### 4.4. Feature Envy

**Signals:** a method resides in one class but makes most decisions based on another object's data and behavior.

**Review questions:**

- Which object's fields does the method access most?
- Do those fields together represent a decision belonging to that other object?
- Is the method duplicating invariants that the owner should protect?
- Can a named behavior be invoked through the owning object's API?
- Would moving the method increase coupling or break boundaries?

**Potentially suitable techniques:** Move Method, Extract Function onto the proper owner, or creating a query/policy API if the decision belongs to another module.

**Do not move a method just because it reads many fields.** An application service may legitimately orchestrate data from multiple modules; what matters is that it does not usurp ownership of their invariants.

### 4.5. Shotgun Surgery

**Signals:** a single change to one rule forces edits across multiple modules or multiple copies of logic.

**Review questions:**

- Do the edited files reflect the same policy?
- Was one copy updated while another copy was missed?
- Why does a single change require multiple owners?
- Is a semantically sound shared abstraction missing, or are module boundaries wrong?
- Is the number of changed files simply due to legitimate layers of one feature?

**Potentially suitable techniques:** Move Method, Extract Module, creating a policy owner, encapsulating data, or clarifying module boundaries.

**Do not conclude Shotgun Surgery solely from a multi-file diff.** A new feature may legitimately update API, database, UI, tests, and monitoring because each part has its own responsibility. The smell appears when a single decision is scattered or changes must touch many places due to unnecessary coupling.

## 5. Summary Table for Choosing an Investigation Direction

| Smell | Notable Signals | Common Risks | Useful Evidence |
| --- | --- | --- | --- |
| Long Method | Multiple steps, branches, abstraction levels | Hard to understand and hard to verify individual rules | Decision map, branch tests, side effects |
| Large Class | Multiple non-cohesive field/method groups | Multiple reasons to change and blurry ownership | Change history, field usage, dependency graph |
| Duplicate Code | Same policy with multiple implementations | Copies drifting apart | Semantic comparison, commits, bug history |
| Feature Envy | Method deeply depends on another object | Invariants placed on the wrong owner | Field access, domain rules, callers |
| Shotgun Surgery | One rule changes in many places | Missed consumers, costly reviews and releases | Change history, call graph, owner map |

This table helps pick the next question, not replace reading code. One smell can appear alongside others: a Large Class may contain a Long Method; Duplicate Code may lead to Shotgun Surgery; Feature Envy may indicate unclear boundaries.

## 6. Review Example: Adding a Free Shipping Policy

Suppose a pull request adds a free shipping rule for GOLD customers when an order reaches a threshold. The diff adds a condition to `CheckoutService`:

~~~ts
function calculateCheckoutShippingFee(
  order: Order,
  customer: Customer,
  destination: Destination
): number {
  if (customer.active && customer.tier === "GOLD" &&
      order.totalVnd >= 1_000_000) {
    return 0;
  }

  return ShippingPolicy.calculate(
    order.itemCount,
    customer.tier,
    destination.country
  );
}
~~~

The code may satisfy the immediate requirement. However, the reviewer discovers that Support Tool has the same free shipping condition using a different threshold; Order Preview calls a different function and does not check `customer.active`.

### 6.1. Reviewing by Goal

First confirm:

- Does the new requirement apply only to checkout or to all channels?
- Is the threshold calculated on the pre-discount or post-discount total?
- Must GOLD be active at order placement time?
- Do Support and Order Preview share the same policy?
- Who owns membership eligibility and who owns shipping fees?

Do not assume all three channels must share the same policy just because the rule names match. Ask the owner and check product requirements.

### 6.2. Classifying Findings

| Finding | Classification | Action |
| --- | --- | --- |
| New condition only added to CheckoutService | Possible duplication or checkout-only scope | Verify policy and consumers |
| Support uses a different threshold | Possible separate policy or drift bug | Ask owner; do not merge prematurely |
| Order Preview does not check active | Behavior difference needing verification | Add tests/specs after confirmation |
| CheckoutService reads multiple Customer fields | Possible Feature Envy | Verify owner of eligibility |
| Method has multiple fee calculation and logging steps | Possible Long Method | Check if an independent business step needs naming |

### 6.3. One Refactoring Direction If the Owner Confirms Shared Policy

If the owner confirms that eligibility and shipping fees share the same semantics across all three consumers, the decision can be placed into a policy:

~~~ts
type ShippingEligibilityInput = Readonly<{
  active: boolean;
  tier: "GOLD" | "SILVER" | "STANDARD";
  totalVnd: number;
}>;

function qualifiesForFreeShipping(
  input: ShippingEligibilityInput
): boolean {
  return input.active &&
    input.tier === "GOLD" &&
    input.totalVnd >= 1_000_000;
}
~~~

Each adapter calls the policy and keeps its own response contract. Tests need to verify boundaries at 999,999 and 1,000,000 VND, active/inactive, each tier, and how `totalVnd` is calculated. This is an illustrative direction; if eligibility belongs to the Membership context and shipping fee belongs to the Shipping context, an appropriate API/contract is needed rather than merging two owners into one shared function.

## 7. Distinguishing Mandatory Feedback from Improvement Suggestions

Not all review comments carry the same severity. They can be categorized as:

| Feedback Type | When to Use | Example |
| --- | --- | --- |
| **Correctness/blocker** | Confirmed bug or severe risk | Missing tenant check, wrong money formula |
| **Behavior/contract regression** | Diff changes behavior outside target scope | Changing error code in a behavior-preserving refactor |
| **Maintainability concern** | New smell significantly increases risk | Copying a policy used across multiple channels |
| **Question** | Lacking context to conclude | Two snippets look alike but semantics are unclear |
| **Suggestion** | Helpful improvement that need not block merge | Clearer helper naming |
| **Follow-up debt** | Real issue but outside reasonable scope | Splitting an unrelated legacy class |

A maintainability comment can be must-fix if it makes the current change error-prone or breaks owner boundaries. However, reviewers need to explain the impact rather than using smell names as judgment labels.

### 7.1. Writing Actionable Comments

A good comment includes:

1. **Location:** specific file/hunk or method.
2. **Observation:** what is happening.
3. **Context:** related rule, owner, caller, or behavior.
4. **Risk:** what could go wrong or become hard to change.
5. **Request:** question, test, or required change.

Example of an insufficient comment:

~~~text
This is duplicate code. Please refactor.
~~~

More specific comment:

~~~text
This free shipping condition is being added in CheckoutService,
while Support Tool also has a condition for the same GOLD program.
I haven't verified whether both places share the same threshold and total calculation.
Could you confirm the owner/policy and add tests for the boundaries?
If semantics match, we should use one owned policy to prevent the two
channels from drifting when the rule changes.
~~~

The second comment states evidence, acknowledges unknowns, and requests a verification step. It does not force the author to create an abstraction before semantics are confirmed.

## 8. When Should Refactoring Be Requested in the Same Pull Request?

Immediate action can be requested when:

- The smell is newly introduced and significantly raises the risk of the change itself.
- The diff modifies a policy in one place while leaving a copy that can cause behavior drift.
- The change exposes private data or breaks module ownership.
- A new method/class bundles unrelated responsibilities and makes behavior hard to test.
- An unintended regression or side effect has been verified.
- A small, self-contained refactor is necessary to protect the new behavior.

Follow-up should be considered when:

- The smell already existed and is unrelated to the current change.
- Refactoring requires changing multiple boundaries or out-of-scope consumers.
- Semantics are unclear and need a business decision.
- Baseline tests are missing, leaving a large change unsafe to control.
- Fixing immediately risks expanding the diff and hurting reviewability.

**Do not use the "boy scout rule" as an excuse for unbounded scope creep.** Improving code as you pass through an area is helpful when small, safe, and relevant; most maintenance work should be logged and prioritized separately.

## 9. Using Tests to Verify Smells and Refactorings

Tests do not directly prove a smell. Tests help prove behavior, reveal diverging implementations, and provide a safety net for refactoring.

### 9.1. Characterization Tests

When legacy code lacks complete specifications, characterization tests record current behavior:

- Representative inputs and current outputs.
- Error codes and failure conditions.
- Side-effect ordering if part of the contract.
- Boundary values, rounding, and null handling.
- Differences across adapters or consumers.

Do not turn every existing behavior into "correct behavior." If a test captures a known bug, mark it clearly to decide whether to fix separately or within approved scope.

### 9.2. Contract Tests

When multiple adapters invoke a shared policy, contract tests confirm each consumer still receives the right:

- Fields, types, defaults, and nullability.
- Status/error codes.
- Event names and payloads.
- Access permissions, tenant scope, and side effects.
- Timing and ordering of guaranteed behaviors.

Contract tests are especially important when refactoring changes module boundaries or extracts logic out of adapters.

### 9.3. Tests Do Not Replace Semantic Verification

If three adapters have three different thresholds, passing tests for each adapter do not prove they should be merged. Before creating a shared policy, confirm whether the differences are bugs, separate rules, or caused by different input data.

## 10. Combining Metrics with Reviews

Static analysis and coverage can help select code areas to inspect:

| Signal | Possible Indication | What the Reviewer Should Do |
| --- | --- | --- |
| Sharp rise in Cyclomatic Complexity | Added decision points | Inspect new branches, tests, and business rules |
| High Cognitive Complexity | Hard-to-follow nesting/flow | Read callers, consider guard clauses or extracting policy |
| Class with many methods/fields | Possible multiple responsibilities | Group methods by capability and reason to change |
| Rising code duplication | Added similar snippets | Compare semantics and owners before merging |
| Drop in branch coverage | Some branches unexecuted | Inspect which branches matter and test gaps |
| High change frequency | Frequently modified code area | Combine bug history and consumers to find hotspots |
| Multiple files editing one rule | Possible Shotgun Surgery | Analyze change history and dependencies |

Do not use metrics to automatically block reviews without conventions and baselines. A parser with many mutually exclusive branches can be reasonable; a function with low CC but global state can still be hard to test.

### 10.1. Comparing Before and After

If a refactor aims to reduce duplication or complexity, record the baseline:

- Number of places holding the policy.
- Number of callers/consumers.
- Number of branches and protecting tests.
- Number of cross-module dependencies.
- Change frequency and related bugs.
- Review effort for similar changes.

After refactoring, measure with the same scope and tools. If metrics improve but code becomes harder to understand or tests become weaker, the refactor has not achieved its goal.

## 11. Risk-Based Review and Prioritization

When review time is limited, inspect high-consequence changes first:

1. Authorization, tenant isolation, and sensitive data.
2. Money, units, rounding, transaction state, and invariants.
3. Persistence, migrations, events, retries, and idempotency.
4. Public APIs, DTOs, errors, and consumer contracts.
5. Dependency direction, module ownership, and side effects.
6. New smells in the changed code area.
7. Naming, formatting, and minor improvement suggestions.

This order helps catch critical risks early. It does not mean readability is unimportant; it allocates review time by impact and blast radius.

## 12. Logging Debt Without Losing Track

A useful follow-up needs enough information for someone else to act on later:

| Field | What to Record |
| --- | --- |
| **Location** | Module, file, symbol, or workflow |
| **Smell/hypothesis** | Long Method, Feature Envy, duplication... |
| **Evidence** | Callers, diff, commits, bugs, tests, or metrics |
| **Impact** | Consequences if left as-is |
| **Owner** | Responsible team/capability |
| **Proposal** | Technique or questions to explore |
| **Effort/confidence** | Rough estimate and unknowns |
| **Revisit condition** | When a related feature, bug, or change occurs |

Follow-up example:

~~~text
Title: Verify GOLD eligibility duplication between Checkout and Support

Evidence:
- Both adapters check active + GOLD tier.
- totalVnd thresholds currently differ.
- No specification confirms whether both channels share the same policy.

Next step:
- Ask Membership and Shipping owners.
- Compare effective timing, thresholds, and total calculation.
- If semantics match, create an owned policy and contract tests.

Revisit:
- Before adding the next loyalty program tier.
~~~

Do not log a smell as a verdict without evidence. Recording "needs verification" is better than creating a backlog item demanding an abstraction extraction without understanding the domain.

## 13. Organizing Reviews for Long-Term Quality Maintenance

A good review process can be sustained through these habits:

- **Change brief:** every sizable change states its goal, behaviors, and contracts to preserve.
- **Ownership:** reviewers match the impacted capabilities and data.
- **Risk-based review:** prioritize areas with high impact, blast radius, and change frequency.
- **Smell questions:** use smell-specific questions rather than treating checklists as rigid rules.
- **Test evidence:** authors list tests run, tests added, and tests not run.
- **Follow-up debt:** out-of-scope issues have owners, evidence, and revisit conditions.
- **Trend review:** periodically inspect hotspots, recurring bugs, duplication, and change lead time.
- **Learning loop:** update conventions when a class of issues recurs instead of just reminding individual reviewers.

### 13.1. Definition of Done for a Small Refactor

A refactoring change can be considered ready for review when:

1. The goal and behaviors to preserve are clearly described.
2. The diff is justified; no unexplained out-of-scope changes exist.
3. Tests protect the relevant behaviors and contracts.
4. Dependencies/ownership after refactoring are clearer or at least not worse.
5. No unintended legacy code paths or duplicate copies remain.
6. Appropriate tests and checks were run; results are reported honestly.
7. Rollout and migration risks are stated if applicable.
8. Out-of-scope follow-ups are logged with owners.

These are guidelines for the team to adapt to the repository and risk level, not a mandatory checklist for every minor edit.

## 14. Common Mistakes When Reviewing Code Smells

**Using smell names instead of explanations.** A "Large Class" comment does not tell which responsibilities the class mixes or what the impact is.

**Demanding refactoring for every touched legacy code area.** That inflates scope and makes the main change hard to review.

**Treating all duplication as identical semantics.** Two contexts may share a formula today while having different owners and roadmaps.

**Counting only lines or methods.** Size does not reveal cohesion, coupling, or impact.

**Forcing a specific pattern.** Strategy, State, or Extract Class only fit when they solve the actual root cause.

**Using coverage as sole evidence.** Coverage does not prove assertions are accurate, semantics are unified, or contracts are preserved.

**Ignoring code smells because tests are green.** Tests may not cover change amplification, ownership, or future change difficulty.

**Extracting helpers mechanically.** Too many helpers lacking business names can force readers to jump contexts.

**Turning every feedback item into a blocker.** Distinguish regressions, significant risks, questions, and suggestions.

**Logging debt without owners or evidence.** The backlog quickly turns into an unactionable list of labels.

**Never revisiting follow-ups.** Logged debt without revisit conditions will be forgotten or accumulate.

## 15. Practice Scenarios

### Scenario A — A Long Method Is Extended

A checkout method is 180 lines long. The pull request adds coupon validation, inventory updates, and event publishing.

**Question:** Should splitting the method be required immediately?

**Hint:** Check whether the method holds multiple responsibilities and side effects; verify that execution order is protected by tests. If the coupon step is a separate policy, Extract Function/Policy may fit. Do not use a line threshold as the sole criterion.

### Scenario B — A Class with Many Fields

A `CustomerService` has 25 fields and many methods, yet all serve customer profile management under a single owner.

**Question:** Is field count enough to conclude Large Class?

**Hint:** No. Group methods by responsibility, callers, and reasons to change. If the class is cohesive with a clear API, it can remain as-is.

### Scenario C — Similar Code with Different Policies

Checkout and Support both check GOLD status, but one applies at order placement time and the other at request handling time.

**Question:** Should a shared eligibility function be created?

**Hint:** Not before semantics are unified. Two contexts use the same term but may have different rules and lifecycles.

### Scenario D — Feature Envy in an Application Service

A use case reads many fields from Order, Payment, and Customer to orchestrate a cancellation workflow.

**Question:** Must the entire method be moved to Order?

**Hint:** Not automatically. Application services may coordinate multiple owners. Identify which decisions belong to each module; move invariants to their owners and keep workflow orchestration at the application layer.

### Scenario E — Many Files Changed for One Feature

A pull request updates routes, DTOs, migrations, UI, tests, and monitoring for one feature.

**Question:** Is this Shotgun Surgery?

**Hint:** Insufficient evidence. These may be necessary layers of a feature. Look for whether the same policy is duplicated or a small change forces edits across multiple implementations with the same responsibility.

### Scenario F — Existing Out-of-Scope Smells

A reviewer spots many code smells in a legacy service, though the pull request only fixes a display bug in an adapter.

**Question:** Should refactoring the entire service be required?

**Hint:** Only if the smell directly affects the fix or poses a risk requiring immediate resolution. Otherwise, log a follow-up with evidence, owner, and revisit condition.

### Scenario G — Green Tests but Changed Contract

A refactor renames a response field; unit tests are updated and all pass, yet no contract test exists.

**Question:** What should the reviewer request?

**Hint:** Verify consumer contracts and the goal. If the API must remain unchanged, restore the old field and add contract tests. If changing is required, provide versioning and migration.

### Scenario H — Metric Increases After Adding a Rule

Cyclomatic Complexity of a policy rises from 4 to 9 after adding three customer types.

**Question:** Should refactoring to Strategy be automatic?

**Hint:** Read the rule, check whether branches are data variations or distinct behaviors, test each type, and inspect change history. A decision table may suffice; Strategy only makes sense when each type has distinct algorithms/behaviors.

## 16. Checklist for Integrating Smell Detection into Reviews

1. **Goal:** Are the requirement and behaviors to preserve clear?
2. **Scope:** Is the smell newly created or worsened by the diff?
3. **Context:** Have callers, owners, capabilities, and bounded contexts been verified?
4. **Long Method:** Are multiple responsibilities, abstraction levels, or side effects mixed?
5. **Large Class:** Do field/method groups have cohesion and a single reason to change?
6. **Duplicate Code:** Do semantics, invariants, units, rounding, and owners truly match?
7. **Feature Envy:** Does the method usurp decisions or invariants of another object/module?
8. **Shotgun Surgery:** Is one rule scattered, forcing edits across many places for the same change?
9. **Evidence:** Do call graphs, tests, metrics, history, or bugs support the assessment?
10. **Behavior:** Are outputs, errors, ordering, data, and side effects preserved?
11. **Tests:** Do tests assert behaviors and contracts rather than just increasing coverage?
12. **Refactoring:** Does the proposed technique address the root cause or merely polish metrics?
13. **Review scope:** Should it be fixed in the PR, clarified via questions, or turned into a follow-up?
14. **Feedback:** Does the comment state clear location, observation, impact, and next step?
15. **Maintenance:** Does debt have an owner, evidence, and revisit condition?

## Takeaways

- **Code smell detection in reviews starts from the change goal and context**, not from mechanically applying checklists or numeric thresholds.
- **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery are structural hypotheses** that must be verified with semantics, callers, owners, tests, and history.
- **Prioritize addressing regressions and smells that directly increase risk in the diff**; log out-of-scope issues as follow-ups with evidence and owners.
- **Review comments should state location, observation, impact, and verification step**, not merely attach smell labels or impose patterns.
- **Sustain quality through tests, ownership, hotspots, and feedback loops** so future changes remain easier to understand, verify, and less prone to technical debt.
