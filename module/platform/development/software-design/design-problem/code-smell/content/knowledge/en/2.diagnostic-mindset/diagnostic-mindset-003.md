# Formulating Hypotheses About Smells Instead of Fixing by Gut Feeling

When reading a long function or seeing several similar blocks of code, the natural reaction is to want to extract functions, consolidate code, or move responsibilities to another class right away. However, a **code smell is only a signal suggesting a design issue**, not a conclusion that the code is wrong or must be modified. Code that looks complex may reflect business rules that are inherently complex; two similar blocks of code may be maintained by two teams with different policies.

In the **Diagnostic Mindset** section of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, we learn how to turn an intuitive impression into a **testable hypothesis**. This approach applies when identifying Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, to uncover risks in responsibilities and maintainability using **context, tests, and metrics**, before choosing an appropriate refactoring technique.

## 1. From Gut Feeling to Testable Questions

Look at three statements:

| Initial statement | Problem in phrasing | Reframed as a hypothesis |
| --- | --- | --- |
| “This function is too long, split it right now.” | Relies only on line count; harm not identified | “The order-placement function holds multiple independently changing responsibilities, so every promotion rule change forces edits near payment logic. If true, change history and tests will show these parts cross-impacting each other.” |
| “There is duplicate code, merge it to keep it clean.” | Confuses syntactic similarity with shared responsibility | “Both shipping calculations share a single base-fee policy. If true, specs, tests, and past base-fee changes will align across both flows.” |
| “This class uses another class's data too much, move the method.” | Hasn't checked contracts, ownership, or dependency costs | “The points calculation method belongs to the customer profile object rather than the calling service. If true, most data and rules are owned by the profile, and moving it will not increase coupling or alter behavior.” |

A good hypothesis has three traits:

1. **Specific:** names the code snippet, business flow, and potential harm instead of vague labels like “ugly,” “dirty,” or “hard to read.”
2. **Explanatory mechanism:** specifies why the sign may cause bugs, prolong change time, spread dependencies, or make testing harder.
3. **Falsifiable:** states which observations or test results would lead us to reject the initial judgment.

Practical phrasing template:

> I observe **[sign]** at **[location/flow]**. I hypothesize that it causes **[specific risk]** because **[mechanism]**. If true, I expect to find **[evidence]**; if I observe **[counter-evidence]**, I will revise or reject the hypothesis.

For example, “the function has 120 lines” is an **observation**; “it merges three responsibilities that change independently” is a **hypothesis**; “three recent requests modified unrelated branches, forcing payment tests to be adjusted repeatedly” can be **supporting evidence**. Line count alone does not prove causality.

## 2. Distinguishing Symptoms, Root Causes, and Consequences

Diagnosis goes astray when three concepts are treated as one:

- **Symptom:** what is visible in code structure, e.g., a method calling many getters on another object or a change touching multiple files.
- **Root cause to find:** misplaced responsibility, poorly drawn module boundaries, duplicated rules, missing abstraction, or essential business complexity.
- **Consequences to verify:** bugs easily spreading elsewhere, high cost of change, difficulty writing isolated tests, rising rework rate, or longer time to understand logic.

The reasoning chain should be:

~~~text
Observe symptom
      ↓
State hypothesis about cause and harm
      ↓
Look for supporting evidence + counter-evidence
      ↓
Keep, reject, or refine hypothesis
      ↓
Decide whether a design change is needed
      ↓
If refactoring: preserve behavior and verify results
~~~

Not every symptom carries significant consequences. A long yet stable function executing a clearly described sequential algorithm with reliable tests may be easier to maintain than a function chopped into dozens of tiny pieces. Conversely, a short function calling too many services with unpredictable side effects may carry high risk.

## 3. Forming Hypotheses for Five Common Code Smell Categories

| Smell | Testable hypothesis | Evidence to look for | What could refute the hypothesis? |
| --- | --- | --- | --- |
| **Long Method** | One function combines responsibilities with different reasons to change | Number of rule groups, branches, shared state variables; change history; difficulty creating tests | Steps form a cohesive algorithm; changes usually move together; splitting makes flow harder to follow |
| **Large Class** | One class owns too many independent domain concepts | Clusters of attributes/methods with low interaction; distinct author/change groups; commit history and test spread | Class is an aggregate with clear shared invariants; splitting breaks consistency boundaries |
| **Duplicate Code** | The same rule is maintained in multiple places, prone to missed edits or drift | Specs, edge-case tests, commits usually editing in tandem, bugs from out-of-sync updates | Blocks are syntactically similar but differ in semantics or change schedules |
| **Feature Envy** | Method sits in the wrong place of responsibility ownership, deeply dependent on another class's data | Which object holds invariants, which data is used, domain model and current dependencies | Method orchestrates multiple objects; moving into one object increases coupling or exposes data |
| **Shotgun Surgery** | A small business change spreads across too many units due to scattered responsibility | List of files edited for one requirement; repeated edit patterns; missed-spot bugs | Edits are needed across clean contract boundaries (API, persistence, UI) and are properly isolated |

Techniques like **Extract Function**, **Extract Class**, **Move Method**, or consolidating shared rules are merely **post-diagnosis options**. Ask “which risk does the new structure solve?” before asking “which refactoring move should I use?”.

## 4. End-to-End Example: Does Duplicated Code Really Mean the Same Rule?

Consider two shipping fee calculation methods, one for retail customers and one for wholesale customers. They share a similar segment for weight-based fees:

~~~ts
type Order = {
  weightKg: number;
  totalVnd: number;
  hasFreeShippingContract: boolean;
};

function retailShippingFee(order: Order): number {
  const baseFee = order.weightKg <= 2 ? 30_000 : 50_000;
  return order.totalVnd >= 500_000 ? 0 : baseFee;
}

function wholesaleShippingFee(order: Order): number {
  const baseFee = order.weightKg <= 2 ? 30_000 : 50_000;
  return order.hasFreeShippingContract ? 0 : baseFee;
}
~~~

A reader might immediately want to merge both functions into one generalized fee function. Yet the two functions differ in their **free-shipping condition**: retail depends on order total; wholesale depends on a contract. Merging all the logic could cause edits to one rule to affect the other.

### Step A: Write Competing Hypotheses

- **H1 — duplicated responsibility:** the *weight-based base fee* formula is a shared rule; copying it risks one side forgetting to update when the rate table changes.
- **H2 — two policies need independence:** even though current rates match, retail and wholesale channels have different owners/change schedules; merging early increases coupling and causes friction when the two rate tables diverge.

These are two possibilities to test, not two conclusions about the system. Only H1 may hold, only H2 may hold, both may hold in different scopes, or there may not be enough data yet.

### Step B: List What to Measure and Ask

| Verification question | How to collect | Meaning for the decision |
| --- | --- | --- |
| Do both channels' base rate tables come from the same regulation source? | Ask business owners, read approved requirement docs | Same regulation is a strong signal supporting extracting just the base fee |
| In past rate-table updates, were both channels modified simultaneously? | Inspect change history, issues, and reviews; compare edit reasons | Distinguishes true rule duplication from coincidental similarity |
| Are there tests at the 2 kg weight boundary and near edges? | Inspect or add tests for current contract | Protects points prone to behavior drift during restructuring |
| Are the free-shipping conditions of the two channels definitely different? | Cross-check specs and test purchase scenarios | Prevents accidentally applying retail policy to wholesale |
| Does merging the formula complicate the API and dependencies? | Prototype alternative design on a small diff, review coupling | Avoids abstractions more general than needed |

### Step C: Tests to Record Current Behavior

Before making changes, at least the following cases are needed. The values below are expectations derived from the **illustrative code snippet**, not the specification of a real system.

| Input | Channel | Current output |
| --- | --- | --- |
| 2 kg, order 499,999 VND, no free-shipping contract | Retail | 30,000 VND |
| 2 kg, order 500,000 VND, no free-shipping contract | Retail | 0 VND |
| Over 2 kg, order 499,999 VND, no free-shipping contract | Retail | 50,000 VND |
| Over 2 kg, order 500,000 VND, has free-shipping contract | Wholesale | 0 VND |
| Over 2 kg, order 500,000 VND, no free-shipping contract | Wholesale | 50,000 VND |

To run automated tests, both functions need to be exported or tested via the public API that calls them. Tests for 0 weight, negative numbers, NaN, or missing data can be added **according to the actual input contract**: do not treat changing how those inputs are handled as refactoring if users could previously observe them.

### Step D: Choose a Change Proportionate to the Evidence

Suppose the product owner confirms *both channels truly use the same base rate table*, usually changing together, while free-shipping rules are separate. A small option is to extract only the **base fee**:

~~~ts
type Order = {
  weightKg: number;
  totalVnd: number;
  hasFreeShippingContract: boolean;
};

function baseShippingFee(weightKg: number): number {
  return weightKg <= 2 ? 30_000 : 50_000;
}

function retailShippingFee(order: Order): number {
  const baseFee = baseShippingFee(order.weightKg);
  return order.totalVnd >= 500_000 ? 0 : baseFee;
}

function wholesaleShippingFee(order: Order): number {
  const baseFee = baseShippingFee(order.weightKg);
  return order.hasFreeShippingContract ? 0 : baseFee;
}
~~~

The output contract of both functions is preserved for supported cases; free-shipping conditions remain separate. If it turns out the two channels are about to have independent rate tables, the right decision may be **not to merge yet**, document the reason, and add tests for each policy. Both decisions can be well-grounded; what matters is that they are based on diagnostic findings, not coding preferences.

**Important technical detail:** the revised version still computes the base fee before checking the free-shipping condition, just like the original version. Moving the calculation inside only the paid branch could cause the weight property to be read a different number of times or in a different order on objects with getters. In real code, preserve execution order and observable side effects; never assume every extraction is safe simply because return values match across a few tests.

## 5. Practical Diagnostic Workflow

A small, repeatable workflow helps avoid two extremes: fixing every signal or ignoring every warning.

### 5.1. Scope the Area and Actual Problem

Note the module, feature, usage flow, owner, and change pressure. A code smell may merit priority when it sits in a frequently modified area that has caused bugs, yet be low urgency when it belongs to a stable, isolated component rarely touched.

Do not read only an isolated method: examine callers, classes/objects it uses, transactions, state variables, exceptions, tests, and external contracts.

### 5.2. Turn Observations into Hypotheses and Counter-Hypotheses

Write a falsifiable statement. For Shotgun Surgery, one might state:

> Every change to customer tier rules forces updates across multiple services because the rule is duplicated. If true, recent changes will repeat the same expression/threshold and tests are easily missed in one service.

At the same time, state an alternative explanation:

> The edited files belong to API, domain, and UI layers, so editing multiple files is necessary to fulfill a cross-layer requirement; no business logic is duplicated.

Having an alternative explanation helps prevent **confirmation bias**: looking only for facts that reinforce the initial belief.

### 5.3. Define Evidence Before Collecting It

Select evidence tailored to the hypothesis:

- **Code structure:** responsibility groups, coupling levels, data paths, conditional branches, where state is declared and used.
- **Change history:** which files a single requirement touched, whether edits carried the same meaning, whether bugs resulted from forgetting one location.
- **Tests:** which tests protect outputs, exceptions, and side effects; which parts are hard to isolate, require excessive mocking, or break frequently on unrelated changes.
- **Business context:** who owns the rule, what is expected to change, whether two similar blocks genuinely must evolve together.
- **Metrics:** number of locations to edit, branch complexity, coupling, duplication, change lead time, and regression bugs.

Measurements must have a **baseline and scope**. For instance, “the function has 18 branches” does not establish risk if it is a syntax parser inherently requiring many cases. “In the last three pricing rule updates, two spots were missed each time leading to hotfixes” is much more direct evidence, if verified in bug history.

### 5.4. Look for Counter-Evidence as Well

Ask: *What would make me keep the current design?* For example, if duplicated code represents two business policies with independent owners and change schedules, merging loses persuasion. If a Large Class guards transactional invariants that must remain consistent, splitting indiscriminately can create greater risk.

Avoid confusing **correlation** with **causation**. Two files appearing together in commits does not prove unnecessary coupling: a requirement may intentionally update both API contract and UI. Read *why* changes happened.

### 5.5. Decide and Record the Rationale

After investigating, four directions are reasonable:

| Decision | When appropriate | Next step |
| --- | --- | --- |
| **Targeted refactoring** | Evidence shows clear design risk, expected benefit outweighs cost, and behavior can be verified | Choose the smallest technique addressing the root cause, write/complete tests, and change incrementally |
| **Add tests or observability** | Reasonable suspicion exists, yet current behavior is unclear or data is lacking | Establish a baseline before changing structure |
| **Monitor, defer with rationale** | Issue is real but rarely changes, low impact, or modification risk is currently high | Record conditions to revisit, e.g., when the feature is about to be extended |
| **Keep as-is** | Evidence refutes the hypothesis or current structure serves requirements well | Briefly note why the smell is not an issue in this context |

“Do not refactor” after verification can be a sound engineering decision. Conversely, having zero reported bugs is insufficient to conclude there is no design problem: cost of change and future bug risk also matter.

## 6. Using Tests and Metrics in Their Proper Roles

### Tests Are Behavioral Evidence, Not a Design Grading Machine

Before restructuring, describe outputs, errors, state transitions, and side effects of affected flows. **Characterization tests** can record current behavior in legacy code; **unit tests** verify isolated rules; **integration/contract tests** verify interactions with databases, APIs, or message brokers.

A green test suite after refactoring provides **risk-reduction evidence**, not absolute proof that two implementations are equivalent. Tests may miss boundary data, concurrency cases, or accidentally rely on internal details. Coverage shows which lines executed, not whether assertions are right or cover critical behaviors.

When spotting a bug while preparing to refactor, document both current behavior and the new expectation. A bug fix should have its own test and goal, because **refactoring strictly defined must preserve observable behavior under the existing contract**.

### Metrics Are Measurements That Support Reasoning

| Metric | Helps answer | Caution |
| --- | --- | --- |
| Line count and branch complexity | Are there areas with many paths to understand/test? | Long or many branches is not inherently wrong; do not apply rigid thresholds |
| Coupling / dependency | Which objects does the component depend on? | Intentional dependencies at abstraction boundaries are not necessarily smells |
| Duplication | Where are syntactically similar blocks located? | Syntactic duplication does not mean duplicated rules |
| Change coupling (co-change) | Which files are often edited for the same requirement? | Distinguish edits for the same reason from cross-layer requirements |
| Number of locations edited per rule | Is the spread of a change growing large? | Must compare requirements of similar complexity |
| Regression bugs, change lead time | Is maintenance risk causing measurable harm? | Influenced by feature difficulty, team experience, and environment |

Do not optimize to “reduce 40 lines” or “increase coverage by 10%” without defining the goal to improve. Evaluate post-change outcomes on similar work or equivalent scenarios, and acknowledge confounding factors.

## 7. Short Diagnostic Sheet Template

Before opening a refactoring pull request, the implementer can fill out the following sheet. This is a tool to guide discussion, not mandatory bureaucracy:

~~~text
Location / flow:
Observed smell:
Specific suspected impact:

H1 - root-cause hypothesis:
H2 - alternative explanation:
Supporting evidence to gather:
What evidence would refute H1:
Verification sources (code, tests, commits, business, metrics):

Current conclusion (sufficient / insufficient evidence):
Decision (refactor / add tests / monitor / keep as-is):
If refactoring, behavior required to preserve:
How to measure benefit and check for regressions:
~~~

**Short filled example:**

- **Sign:** same weight-based base fee formula appears in two shipping flows.
- **H1:** both flows share one base rule; independent edits risk rate-table drift.
- **H2:** the two rate tables will be managed separately in the next product cycle.
- **Evidence to verify:** specs from both channel owners, commits modifying rate tables, 2 kg boundary tests.
- **Decision:** extract only the base formula if evidence confirms H1 and no independence constraint blocks it; keep each channel's free-shipping condition separate.
- **Behavior protection:** tests at 2 kg, near the 500,000 VND order-total threshold, with/without free-shipping contract.

If **evidence** is not yet available, write “unverified” rather than writing a conclusion that sounds certain.

## 8. Case Exercises

### Case 1: Long Method

A 140-line method handles report generation including parameter validation, data fetching, aggregation, formatting, and file writing. Each quarter the team only modifies formatting, yet several aggregation tests frequently break afterward.

**Question:** State one hypothesis, one alternative hypothesis, two sources of evidence, and a refactoring option if the hypothesis is supported.

**Hint:** One can hypothesize that formatting and aggregation share unnecessary intermediate state, causing formatting edits to affect calculations. An alternative explanation is that aggregation tests assert formatted output as well, so failures match the test contract. Read assertions, callers, data flow, and change history. Only once mixed responsibilities are confirmed should Extract Function be considered to separate formatting while preserving results, errors, and file-writing order.

### Case 2: Shotgun Surgery

A business request to rename a field forces the team to edit seven files: public DTO, mapper, domain, repository, migration, API documentation, and UI.

**Question:** Does the number of edited files prove Shotgun Surgery? What additional evidence is needed?

**Hint:** Not enough. Cross-layer renaming may legitimately require updating distinct contracts. Check whether the same transformation rule or business name is needlessly duplicated in multiple places, whether missed updates caused bugs, and whether proper mapping mechanisms exist to isolate changes. Do not merge distinct responsibility layers solely to shrink file count.

### Case 3: Feature Envy

A method in `OrderService` accesses multiple fields of `Customer` to compute a discount level. However, the discount also depends on campaigns, delivery region, and timing.

**Question:** Should `Move Method` to `Customer` be applied right away?

**Hint:** Determine who owns the discount policy and which data represents `Customer` invariants. The method may be orchestrating multiple policies, and moving everything into `Customer` would make that class know too much about promotions, shipping, and time. Consider a dedicated policy object or keeping the current orchestration, only after verifying dependencies, tests, and future change requirements.

## 9. Self-Assessment Before Deciding to Modify

Answer five questions for yourself: (1) Am I describing an **observed symptom** or already concluding the root cause? (2) If my hypothesis is wrong, what data could show that? (3) Which business rules and responsibilities will be affected if I change the design? (4) Which tests protect current behavior, including side effects and edge cases? (5) After refactoring, what evidence will I use to evaluate improved maintainability?

When these cannot be answered yet, a small investigative step is usually worth more than a large structural change.

## Takeaways

- **Code smells are signals to investigate, not commands to refactor.** The same sign can carry different meanings across different business contexts.
- **A good hypothesis must be specific and falsifiable.** Always look for alternative explanations and counter-evidence against the initial impression.
- **Evidence comes from multiple sources:** code, callers, change history, business requirements, tests, metrics, and operational experience; never use a single measurement as a substitute for full context.
- **Choose actions based on real risk and benefit:** refactor when the goal is clear, add tests when a baseline is missing, or keep as-is when the hypothesis does not hold.
- **When refactoring, preserve behavior under the existing contract** and verify at the appropriate level. Structural improvements only matter when they make understanding, modifying, and maintaining software safer.
