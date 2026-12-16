# Evaluating Branch Complexity and Control-Flow Readability

A shipping fee calculation function has several conditions based on country, customer tier, account status, and order total. When adding a new policy, the developer has to trace through multiple nested branches to see which condition takes precedence. Existing tests still pass, yet reviewers struggle to confirm whether the case of a GOLD customer abroad whose order meets the free-shipping threshold is covered.

To evaluate this issue, we need to look at **branch complexity** and **control-flow complexity**. Metrics such as **Cyclomatic Complexity**, **Cognitive Complexity**, **NPath Complexity**, nesting depth, and branch coverage describe different aspects of the code. They are signals to ask questions and choose where to inspect more closely; they are not automated scores that decide whether code is good or bad.

A function with many branches may simply express a genuinely complex business rule. Conversely, a function with only a few branches that relies on global state, side effects, and obscure call ordering can still be very hard to maintain. Therefore, measurements must be combined with reading the code, input examples, tests, change history, and domain knowledge.

This lesson belongs to the **Tools and Metrics** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to identify code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, verify them with context, tests, and metrics, and select an appropriate refactoring. This lesson focuses on using metrics to evaluate branches and control flow, then deciding whether simplification is warranted.

## 1. What Are Control Flow and Branches?

**Control flow** describes the order in which a program can execute statements. Flow can proceed linearly, branch, loop, exit early, or handle exceptions.

~~~text
              Start
                |
                v
         Order has items?
            /      \
          No       Yes
           |        |
           v        v
        Fee 0    Select country
                    /    \
                  VN     Other
                  |       |
                  v       v
             Select customer tier
                    |
                    v
               Return fee
~~~

A **branch** is a choice in the flow, typically arising from `if`/`else`, `switch`/`case`, conditional operators, or loop conditions. A branch can contain further branches, creating many possible execution paths.

### 1.1. Three Concepts Not to Conflate

- **Decision point:** a point in code where a decision is made, such as `if` or `case`.
- **Execution path:** a specific sequence of choices from entry to exit.
- **Branch coverage:** the proportion of branches/decision outcomes executed by tests.

A function with 5 decision points does not mean there are only 5 execution paths. Choices can combine, nest, or loop multiple times. Conversely, 100% branch coverage does not prove every input combination has been tested.

## 2. What Does Cyclomatic Complexity Measure?

**Cyclomatic Complexity (CC)**, commonly associated with Thomas McCabe's method, estimates the number of linearly independent paths in a function or program's control-flow graph. For a simple connected graph, the formula is commonly stated as:

\[
M = E - N + 2P
\]

Where:

- **E:** number of edges in the control-flow graph.
- **N:** number of nodes.
- **P:** number of connected components in the graph; for a single normal function, `P = 1`.

In a common counting convention for a single function, you can start at **1** and add decision points such as `if`, `else if`, loops, `case`, and `catch`. Exact counting depends on the tool and metric variant; some tools also count logical operators inside compound expressions.

### 2.1. Example of Counting Decision Points

~~~ts
function shippingFee(
  country: "VN" | "OTHER",
  tier: "GOLD" | "SILVER" | "STANDARD"
): number {
  if (country === "VN") {
    if (tier === "GOLD") return 0;
    if (tier === "SILVER") return 20_000;
    return 50_000;
  }

  if (tier === "GOLD") return 80_000;
  if (tier === "SILVER") return 100_000;
  return 120_000;
}
~~~

Using the simple **1 + decision points** count, the function has 5 `if` statements, so CC is **6**. This is an illustrative count for this code snippet; a tool may report a different number if it counts logical expressions, `switch`, exceptions, or other constructs according to its own rules.

CC helps answer the question: **what is the minimum number of linearly independent paths to consider when inspecting control structure?** It does not indicate which paths matter most to the business, how many boundary values each branch has, or directly measure code readability.

### 2.2. CC Is Not the Required Number of Tests

CC = 6 does not mean exactly 6 tests are needed. One test can traverse multiple branches, while certain combinations only trigger when conditions align in specific ways. The number of tests needed depends on:

- Input conditions and value domains.
- Whether branches are mutually exclusive or combinable.
- Boundary values and errors to guard against.
- Invariants, side effects, and contracts to verify.
- Risk level of each branch.

Use CC to **estimate structure**, then design tests from business rules and real risks.

## 3. What Does Cognitive Complexity Measure?

**Cognitive Complexity** (popularized by SonarSource) aims to estimate how hard control flow is for humans to read and understand. It typically increases when code contains:

- Control structures that break linear flow: `if`, `for`, `while`, `catch`, `switch` per tool rules.
- Nested structures, forcing the reader to retain extra context.
- Certain complex chains of logical operators or flow jumps such as labeled `break`/`continue`.

An important distinction: **nesting depth can raise Cognitive Complexity much faster than Cyclomatic Complexity**. Two functions with the same number of decision points—one using guard clauses at the top, the other nested 4 levels deep—can feel very different to read.

### 3.1. Comparing Two Ways of Writing

~~~ts
type Order = Readonly<{
  items: readonly unknown[];
  customer: Readonly<{ active: boolean }>;
  address: object | null;
}>;

function canShipNested(order: Order | null): boolean {
  if (order !== null) {
    if (order.items.length > 0) {
      if (order.customer.active) {
        if (order.address !== null) {
          return true;
        }
      }
    }
  }
  return false;
}

function canShipWithGuards(order: Order | null): boolean {
  if (order === null) return false;
  if (order.items.length === 0) return false;
  if (!order.customer.active) return false;
  if (order.address === null) return false;
  return true;
}
~~~

Both functions express the same sequence of conditions assuming a valid `Order`. The second version makes each rejection reason explicit and reduces nesting depth. Depending on metric rules, the number of decisions remains similar while Cognitive Complexity is typically lower due to reduced nesting.

**Guard clauses are not always better.** If multiple branches share cleanup, a transaction, or a resource that must close exactly once, early returns can make release logic harder to follow. Check `try`/`finally`, resource lifetimes, and side effects before refactoring.

## 4. NPath Complexity and Rapid Path Growth

**NPath Complexity** estimates the number of possible execution paths through a function based on how branches combine. Unlike CC, NPath tends to grow multiplicatively when independent decisions follow one another sequentially.

For example, with three independent conditions, each having two outcomes:

~~~text
Condition A: true / false  -> 2 possibilities
Condition B: true / false  -> 2 possibilities
Condition C: true / false  -> 2 possibilities

Maximum combinations: 2 x 2 x 2 = 8
~~~

With `n` independent Boolean conditions having two outcomes each, the maximum number of combinations is `2^n`. However, real programs may preclude certain combinations, some branches may be unreachable, and loops create unbounded execution sequences unless iterations are bounded. Thus, this serves as a model to understand **path explosion**, not an exact count for every program.

### 4.1. How Do CC and NPath Differ?

| Metric | Focuses On | Used to Ask |
| --- | --- | --- |
| **Cyclomatic Complexity** | Number of linearly independent paths | How many independent decision points exist in the structure? |
| **Cognitive Complexity** | Effort to follow and understand flow | How much nested context must the reader hold in mind? |
| **NPath Complexity** | Possible execution paths per tool model | Are branch combinations growing too rapidly? |
| **Nesting depth** | Depth of nested structures | Can a decision be read without tracking many layers? |
| **Branch coverage** | Branches executed in tests | Have tests exercised both required true/false targets? |

Do not pick a single metric and ignore the rest. A function with low CC yet a long Boolean expression, multiple side effects, and hidden state can still be hard to understand; high NPath can reflect valid combinations of a genuinely complex rule.

## 5. Reading Complexity in Business Context

Before concluding a function is overly complex, ask:

1. Do the branches represent **distinct business rules** or merely convoluted code?
2. Do any branches repeat the same behavior and fit a decision table?
3. Do any conditions depend on external state or call order?
4. Which cases are impossible given domain invariants?
5. Do the branches share the same owner and reason to change?
6. Can individual decisions be named with small meaningful functions?
7. Do tests verify observable behavior at key boundaries?

For example, country-specific tax rules may have many branches because laws genuinely differ. Collapsing everything into one generic formula to lower CC may erase semantics. In that case, **extracting named per-jurisdiction policies** can improve clarity even if total branches across the module do not decrease.

## 6. Before Refactoring: Nested Branches and Repeated Conditions

Consider the following TypeScript function. The fee amounts are **illustrative data**, not real-world policies:

~~~ts
type Country = "VN" | "OTHER";
type CustomerTier = "GOLD" | "SILVER" | "STANDARD";

type ShippingOrder = Readonly<{
  itemCount: number;
  totalVnd: number;
}>;

type ShippingCustomer = Readonly<{
  active: boolean;
  tier: CustomerTier;
}>;

type ShippingDestination = Readonly<{
  country: Country;
}>;

function calculateShippingFee(
  order: ShippingOrder,
  customer: ShippingCustomer,
  destination: ShippingDestination
): number {
  let fee = 0;

  if (order.itemCount > 0) {
    if (destination.country === "VN") {
      if (customer.tier === "GOLD") {
        fee = 0;
      } else if (customer.tier === "SILVER") {
        fee = 20_000;
      } else {
        fee = 50_000;
      }
    } else {
      if (customer.tier === "GOLD") {
        fee = 80_000;
      } else if (customer.tier === "SILVER") {
        fee = 100_000;
      } else {
        fee = 120_000;
      }
    }
  }

  if (order.totalVnd >= 1_000_000 && customer.active) {
    fee = 0;
  }

  return fee;
}
~~~

### 6.1. Behavioral Specification Before Changing Code

- If `itemCount` equals 0, the fee is 0.
- If there are items and shipping within VN: GOLD = 0, SILVER = 20,000, STANDARD = 50,000 VND.
- If there are items and shipping outside VN: GOLD = 80,000, SILVER = 100,000, STANDARD = 120,000 VND.
- If the order total is 1,000,000 VND or more **and** the customer is active, shipping is free, even if the tier fee is non-zero.
- `itemCount` is a non-negative safe integer; `totalVnd` is a non-negative integer in VND. The `country`/`tier` enums accept only the declared values.
- Input values are already normalized per the example's preconditions; the function performs no I/O.

Writing the specification first helps separate refactoring from business-logic changes. Changing the threshold or altering free-shipping precedence is a behavioral change requiring separate review.

### 6.2. Evaluating the Signals

- The function branches on `itemCount`, `country`, `tier`, and order threshold.
- Tier selection repeats across the two `country` regions.
- Nesting forces the reader to hold `country` in mind before understanding `tier`.
- The free-shipping check at the end can override earlier results; this ordering is part of behavior.
- The `country x tier x active x threshold` combinations require rule-based tests, not just a single happy path.

CC tells us the decision point count; Cognitive Complexity reflects nesting and structure; NPath or combinatorial analysis highlights how many cases to consider. None of the metrics automatically tells you whether the final free-shipping branch has the right business precedence.

## 7. After Refactoring: Decision Table and Guard Clauses

In this example, the base fee depends on two dimensions: **country** and **tier**. It can be expressed as a strongly typed data table, with the free-shipping condition applied in one place:

~~~ts
type Country = "VN" | "OTHER";
type CustomerTier = "GOLD" | "SILVER" | "STANDARD";

type ShippingOrder = Readonly<{
  itemCount: number;
  totalVnd: number;
}>;

type ShippingCustomer = Readonly<{
  active: boolean;
  tier: CustomerTier;
}>;

type ShippingDestination = Readonly<{
  country: Country;
}>;

const shippingRates: Record<
  Country,
  Record<CustomerTier, number>
> = {
  VN: {
    GOLD: 0,
    SILVER: 20_000,
    STANDARD: 50_000,
  },
  OTHER: {
    GOLD: 80_000,
    SILVER: 100_000,
    STANDARD: 120_000,
  },
};

function calculateBaseShippingFee(
  tier: CustomerTier,
  country: Country
): number {
  return shippingRates[country][tier];
}

function calculateShippingFee(
  order: ShippingOrder,
  customer: ShippingCustomer,
  destination: ShippingDestination
): number {
  if (order.itemCount === 0) return 0;

  if (order.totalVnd >= 1_000_000 && customer.active) {
    return 0;
  }

  return calculateBaseShippingFee(
    customer.tier,
    destination.country
  );
}
~~~

**What improved:**

- The rate table displays every `country x tier` combination clearly.
- Free-shipping logic appears only once.
- The main function has two guard clauses and one named call.
- Adding a tier or country makes it obvious where the table and tests must be updated.

**What must be preserved:** empty-order free shipping is checked first; threshold and active-status free shipping retains its previous precedence; the rate table keeps all original values. Refactoring must not alter rules or drop any combination.

### 7.1. Decision Table Before and After

| Country | Tier | Base Fee (VND) |
| --- | --- | ---: |
| VN | GOLD | 0 |
| VN | SILVER | 20,000 |
| VN | STANDARD | 50,000 |
| OTHER | GOLD | 80,000 |
| OTHER | SILVER | 100,000 |
| OTHER | STANDARD | 120,000 |

Free-shipping conditions:

| Condition | Result |
| --- | --- |
| `itemCount === 0` | 0 VND |
| `totalVnd >= 1,000,000` and `active === true` | 0 VND |
| Remaining cases | Use fee from table |

A decision table makes code easier to verify when variants are **data**. If each tier has a distinct algorithm, side effects, or different dependencies, a plain numeric table no longer suffices; in that case, an explicit policy/Strategy with a contract is needed.

## 8. Types of Coverage and What Questions They Answer

| Coverage | Checks | Does Not Prove |
| --- | --- | --- |
| **Statement coverage** | Were statements executed? | True/false outcomes of decisions |
| **Branch coverage** | Were decision branches/targets executed? | All combinations of conditions |
| **Condition coverage** | Did each sub-condition evaluate to both true and false? | All combined combinations of conditions |
| **MC/DC** | Can each Boolean condition independently affect the decision outcome? | Every single path through the program |
| **Path coverage** | Were defined paths executed? | Unbounded loop iterations or the entire input domain |

**100% branch coverage is not synonymous with 100% path coverage.** With a compound condition `A && B`, tests may hit both the true and false branches without proving each individual condition independently drives the outcome. MC/DC is used in certain high-assurance domains, though it is not the default target for every application.

### 8.1. Branch Coverage for the Fee Function

A test suite needs at least these scenarios:

- Empty order.
- Non-empty order with country `VN`.
- Non-empty order with country `OTHER`.
- Each tier within each country.
- Order totals just below, exactly at, and above 1,000,000 VND.
- Active and inactive customers when order total reaches the threshold.

Testing the Cartesian product of every value is not required if a decision table or equivalence partitioning justifies the input groups. However, there must be tests for **every rule and critical boundary**.

## 9. Tests to Protect Branches and Behavior

~~~ts
import { describe, expect, it } from "vitest";

describe("calculateShippingFee", () => {
  it("is free when order has no items", () => {
    expect(calculateShippingFee(
      { itemCount: 0, totalVnd: 2_000_000 },
      { active: false, tier: "STANDARD" },
      { country: "OTHER" }
    )).toBe(0);
  });

  it.each([
    ["VN", "GOLD", 0],
    ["VN", "SILVER", 20_000],
    ["VN", "STANDARD", 50_000],
    ["OTHER", "GOLD", 80_000],
    ["OTHER", "SILVER", 100_000],
    ["OTHER", "STANDARD", 120_000],
  ] as const)(
    "applies rate table for %s / %s",
    (country, tier, expected) => {
      expect(calculateShippingFee(
        { itemCount: 1, totalVnd: 100_000 },
        { active: false, tier },
        { country }
      )).toBe(expected);
    }
  );

  it("is free when order meets threshold and customer is active", () => {
    expect(calculateShippingFee(
      { itemCount: 1, totalVnd: 1_000_000 },
      { active: true, tier: "STANDARD" },
      { country: "OTHER" }
    )).toBe(0);
  });

  it("is not free when threshold is met but customer is inactive", () => {
    expect(calculateShippingFee(
      { itemCount: 1, totalVnd: 1_000_000 },
      { active: false, tier: "STANDARD" },
      { country: "OTHER" }
    )).toBe(120_000);
  });

  it("is not free when customer is active but order is below threshold", () => {
    expect(calculateShippingFee(
      { itemCount: 1, totalVnd: 999_999 },
      { active: true, tier: "STANDARD" },
      { country: "OTHER" }
    )).toBe(120_000);
  });
});
~~~

This test suite covers the rate table, guard clauses, and both halves of the compound condition. If you need to prove each condition's independent effect, add cases per condition coverage/MC/DC criteria. These examples are illustrative tests and have not been executed in this lesson's repository.

### 9.1. Do Not Test Solely to Raise Coverage Percentage

A test that calls a function with arbitrary inputs without asserting results can boost statement coverage while failing to protect behavior. Tests should have:

- A name expressing the rule.
- Deterministic inputs.
- Expected results or errors.
- Boundary values when conditions involve thresholds.
- Assertions on side effects if side effects belong to the contract.

## 10. Nesting Depth and Boolean Expressions

A function may not be very long yet remain hard to read because of deeply nested conditions:

~~~ts
if (order !== null) {
  if (order.customer !== null) {
    if (order.customer.active) {
      if (order.totalVnd >= threshold && !order.isGift) {
        approve();
      }
    }
  }
}
~~~

You can express the business condition by name:

~~~ts
function isEligibleForAutomaticApproval(order: Order): boolean {
  return order.customer !== null
    && order.customer.active
    && order.totalVnd >= threshold
    && !order.isGift;
}

if (order !== null && isEligibleForAutomaticApproval(order)) {
  approve();
}
~~~

The latter reduces nesting at the call site and names the decision. However, if `isEligibleForAutomaticApproval` merely moves a long expression into another function without a clearer name or contract, the difficulty is only relocated. Choose names that convey **domain meaning**, not generic names like `checkConditions`.

### 10.1. When to Extract Booleans Into Named Variables

~~~ts
const isLargeOrder = order.totalVnd >= 1_000_000;
const qualifiesForFreeShipping =
  isLargeOrder && customer.active;

if (qualifiesForFreeShipping) {
  return 0;
}
~~~

Named variables help readers understand conditions. However, do not create dozens of variables like `condition1`, `isValid2`, `checkA`; they add no semantics. Name **meaningful decisions**, do not merely rename syntax.

## 11. Switch, Polymorphism, and Decision Tables

Not every `switch` is a smell. A small, exhaustive `switch` over an enum can be very readable. Only replace it with Strategy or polymorphism when branches represent **interchangeable behaviors**, contain substantial distinct logic, or evolve independently.

| Decision Shape | Potentially Appropriate Representation |
| --- | --- |
| Fee tiers are just numbers per country/tier pair | Decision table or typed map |
| Each shipping method has its own algorithm | Strategy |
| Each state has distinct transitions and behavior | State pattern or state machine |
| Simple mutually exclusive conditions | Guard clauses |
| Several branches share processing but differ in inputs | Extract function |
| Rules belong to different bounded contexts | Separate policies and adapters, not one global switch |

Every new abstraction carries a cost: interfaces, factories, wiring, tests, and cognitive overhead. Introduce one only when it makes **responsibilities and reasons to change clearer**.

## 12. Using Tools to Measure Cyclomatic/Cognitive Complexity

Static analysis tools can report metrics per file, class, or function. Common options include:

| Tool | Capabilities | Notes |
| --- | --- | --- |
| **ESLint complexity rule** | Reports function Cyclomatic Complexity in JavaScript/TypeScript | Requires tuning threshold; does not fully measure cognitive difficulty |
| **SonarQube / SonarCloud** | Cyclomatic/Cognitive Complexity, issues, duplication, and quality gates | Metrics and rules depend on language analyzer/version |
| **Lizard** | Cyclomatic Complexity, line counts, and function info across multiple languages | Check parser support for your project's language/version |
| **Code Climate or similar platforms** | Reports maintainability and hotspots per config | Calculations, thresholds, and integrations may differ |
| **Coverage tools** | Statement/branch/function coverage | Coverage is not complexity; read alongside test reports |

### 12.1. ESLint

For projects already using ESLint, you can enable the `complexity` rule:

~~~js
// Example ESLint configuration:
export default [
  {
    rules: {
      complexity: ["warn", 10],
    },
  },
];
~~~

The threshold **10** here is an example to start discussion, not a rule for every function. Some orchestration functions or parsers legitimately exceed the threshold; a function below the threshold can still be hard to understand due to state, naming, and side effects.

You can run lint via an existing script in `package.json`:

~~~bash
npm run lint
~~~

If the project lacks that script, inspect the actual configuration before adding new commands. Do not install tools solely because a lesson shows an example.

### 12.2. SonarQube/SonarCloud

Sonar can display Cognitive Complexity for functions and files alongside nesting or code smell rules. When reading reports:

- Inspect the exact function and code segments contributing to the score.
- Open issues to see which rules increased the score.
- Check whether branches reflect necessary business logic.
- Track trends over time, not just a single commit's score.
- Avoid lowering quality gate failures by mechanically splitting functions or suppressing rules without explanation.

Rule names and calculations can change across analyzer versions. Use the documentation for the version your project runs when interpreting numbers.

### 12.3. Lizard

Lizard can be run from the terminal if installed in the environment:

~~~bash
lizard src
~~~

Output typically lists functions and metrics such as CCN, line counts, and parameter counts depending on configuration/version. Use it to locate **hotspots to read**, not to automatically refactor or reject code simply because a number exceeds a threshold.

## 13. Reading Metrics at the Right Level

Reports can aggregate by function, class, file, or entire project. Know **the denominator and scope** before comparing.

| Scope | Question | Caution |
| --- | --- | --- |
| Function | Which function has many branches or is hard to follow? | A complex adapter function may not be a domain hotspot |
| Class | Does one class hold extensive control logic? | Total class CC may sum many independent methods |
| File | Which file contains complex functions? | Long file does not imply one difficult function |
| Module | Which capability has many hotspots? | Aggregation can hide high-risk functions |
| Repository | Is overall complexity rising or falling? | Averages can mask outliers |

**Do not compare two tools or two versions as if metrics were identical** when counting rules differ. When changing tools/versions, establish a new baseline and explain the methodology change.

### 13.1. Averages Can Hide Hotspots

Suppose a module has 40 functions: 39 have CC = 2 and one has CC = 35. The average may not look alarming, yet the CC = 35 function still deserves attention. Conversely, a module with many CC = 8 functions is not necessarily hard to maintain if each is small, well-named, and clearly tested.

Look at:

- Peak values and distribution.
- Functions modified frequently.
- Functions associated with bugs or incidents.
- Functions with weak tests or difficult setups.
- Functions on critical business paths.

## 14. Combining Complexity With Coverage and Change History

Metrics are only useful when combined with other evidence:

| Complexity | Branch Coverage | Change/Bug History | Investigation Direction |
| --- | --- | --- | --- |
| High | Low | Frequently changed, buggy | Prioritize analysis and testing before refactoring |
| High | High | Rarely changed, stable behavior | Check if complexity reflects real rules; avoid refactoring just to lower numbers |
| Low | Low | Buggy | May lack tests, have hidden dependencies, or unclear boundaries |
| Low | High | Frequently changed | Inspect coupling, naming, side effects, and contracts |
| High | No data | Unknown | Establish baseline, add tests, and find owner before concluding |

A **hotspot** often stands out when changes cluster in the same code area and that area has high complexity or defect rates. Combining version control history with metrics helps pick refactoring targets with more value than simply targeting the highest-CC function.

### 14.1. Metrics Support Review, They Do Not Replace It

Ask:

- Which branches are routinely modified together for a single requirement?
- Do two branches perform the exact same behavior?
- Are any branches unreachable due to invariants?
- Do conditions depend on global state or time?
- Does the method name reflect the business decision?
- Could a stakeholder verify a decision table for the logic?
- Does one change break multiple unrelated tests?

## 15. How to Set Thresholds and Quality Gates

There is no single CC or Cognitive Complexity threshold right for every language, project, and function type. A threshold is meaningful only when you know:

1. Which tool and version compute the metric.
2. Whether you are measuring functions, classes, or files.
3. What the existing codebase baseline looks like.
4. Which function types naturally have higher complexity, such as parsers, protocol handlers, or state machines.
5. How much capacity and time the team has to address warnings.
6. Whether the rule applies to new code, changed code, or all legacy code.

A controlled adoption approach:

- Measure the module-wide baseline.
- Apply rules to new code or modified functions.
- Prioritize hotspots with high bug/change frequency.
- Allow exceptions with rationale and an owner.
- Monitor trends and adjust thresholds once data accumulates.
- Never turn score reduction into individual reward/punishment targets.

If a team optimizes strictly for scores, code can get fragmented into one-line functions, creating unnecessary abstractions and forcing readers to jump across many files. **A good metric leads to good questions and good decisions**, not low numbers at any cost.

## 16. Refactor by Root Cause, Not by Score

| Observed Cause | Potentially Suitable Technique | Post-Change Check |
| --- | --- | --- |
| Deep nesting solely for input validation | Guard clauses | Are validation order and errors preserved? |
| Branches represent tabular data | Decision table / lookup map | Are all combinations and defaults explicit? |
| Repeated processing across branches | Extract Function | Does the new function have a clear name and owner? |
| Each variant has its own algorithm | Strategy/Polymorphism | Is the contract substitutable? |
| Switch handles state transitions | State machine | Are valid and invalid transitions tested? |
| Hard-to-read Boolean condition | Extract predicate / named variable | Does the name express business meaning? |
| Branches handle multiple responsibilities | Extract Class/Move Method | Did cohesion and dependencies improve? |
| Branches depend on global/time/random | Inject dependency or pass context | Are tests deterministic and is state owned? |
| Similar conditions duplicated across modules | Consolidate policy if semantics match | Avoid breaking boundaries or merging distinct policies? |

### 16.1. Refactor Step by Step

1. Write characterization tests for current behavior.
2. Document decisions and branch precedence order.
3. Change one construct at a time: guard clause, named predicate, or data table.
4. Run relevant tests and inspect the diff to verify behavior is unchanged.
5. Re-measure metrics with the same tool/version.
6. Re-read the new function from the perspective of someone unfamiliar with the code.
7. If the metric drops yet requires jumping across many helpers or abstractions, consider adjusting.

## 17. Common Metric Interpretation Mistakes

**Treating CC as the required test count.** CC = 10 does not mean exactly 10 tests are required. Tests must be designed around rules, branches, boundaries, and risk.

**Treating 100% branch coverage as testing every combination.** Every branch may execute while compound condition combinations remain untested.

**Using CC to conclude code is readable.** CC does not measure variable names, domain language, hidden state, side effects, or required domain knowledge.

**Treating Cognitive Complexity as objective truth.** It is a heuristic defined by tool rules; two people may experience difficulty differently, and analyzers can change formulas.

**Splitting functions just to pass a threshold.** If helpers lack meaningful names, create no real boundaries, and force constant jumping, difficulty merely shifts around.

**Deleting branches because they are hard to test.** A branch may guard an invariant or regulatory requirement. Verify business rules before removing it.

**Replacing every switch with Strategy unnecessarily.** A data table or small exhaustive `switch` can be easier to read than a class hierarchy.

**Ignoring exceptions and early returns.** Exit paths, `finally` blocks, and side effects can be vital parts of control flow.

**Comparing numbers from different tools.** Know the formulas and scope before concluding a metric rose or fell.

**Using thresholds as personal KPIs.** That encourages gaming numbers rather than reducing risk and improving maintainability.

## 18. Practice Scenarios

### Scenario A — High CC With Clear Rules

A parser handles 12 mutually exclusive tokens via a `switch`; each case is short, exhaustive, and has tests for every token. CC exceeds the internal threshold.

**Question:** Should it be split into 12 Strategy classes?

**Hint:** Not necessarily. A `switch` may accurately reflect the grammar. Inspect cognitive difficulty, change frequency, and likelihood of adding tokens; keep the simple structure if it is easy to read and test.

### Scenario B — Low CC Yet Hard to Understand

A function has CC = 2 yet reads tenant info from `AsyncLocalStorage`, mutates a singleton, and emits events.

**Question:** Which risks do the metrics fail to reflect?

**Hint:** CC measures branches, not hidden dependencies or shared state. Inspect ownership, side effects, test isolation, and dependency boundaries.

### Scenario C — High Branch Coverage With Missing Combinations

The condition `isPremium && isActive` has 100% branch coverage, yet tests only cover both true and both false.

**Question:** Which cases remain unexamined?

**Hint:** The two mixed combinations (one true, one false). If assurance requires proving each condition independently affects the outcome, examine condition coverage or MC/DC.

### Scenario D — Many Branches Differing Only by Data

A fee function has 20 branches by country and customer tier; each branch only returns an amount.

**Question:** Which technique should be tried first?

**Hint:** A typed decision table/lookup map, followed by testing all valid combinations. If each combination develops its own algorithm, consider policy/Strategy.

### Scenario E — Guard Clauses Alter Behavior

An old function checked permissions before validating input data. After refactoring, guard clauses check data first and return different errors.

**Question:** Why is reducing branch count not enough?

**Hint:** Validation order and error responses are observable behavior. Write tests for inputs with multiple invalid conditions and preserve precedence per contract.

### Scenario F — Rapidly Growing NPath

A function has 8 sequential independent Boolean conditions. The team assumes testing each condition once suffices.

**Question:** What is the risk?

**Hint:** Up to 256 Boolean combinations exist before constraints apply. You do not necessarily have to test all of them if equivalence classes and invariants hold, yet critical interactions and combined conditions must be analyzed.

### Scenario G — Metric Drops, Code Becomes Harder to Read

A team splits a function into 14 one-line helpers named `checkA`, `checkB`, `doStep3`; Cognitive Complexity drops.

**Question:** Should the refactoring be kept?

**Hint:** Read the flow from the caller and check whether helpers carry domain names and cohesion. Consider recombining or renaming clearly; a lower metric does not offset context-switching cost.

### Scenario H — Unreachable Branch

A static analyzer reports that the branch `quantity < 0` is never executed; domain invariants and schemas already guarantee `quantity` is non-negative.

**Question:** Should the check be deleted?

**Hint:** Identify the trust boundary. If data could arrive from an unvalidated source, the check may serve as defense-in-depth. If invariants are enforced at the boundary and the check is purely redundant, it can be removed after documenting the contract.

## 19. Checklist for Evaluating Branch and Control-Flow Complexity

1. **Scope:** Is the metric measuring a function, class, file, or module? Which tool and version?
2. **Cyclomatic:** How many decision points and independent paths exist per tool conventions?
3. **Cognitive:** Do nesting, Boolean expressions, and flow jumps force readers to hold too much context?
4. **NPath:** Do sequential branches cause combinations to grow rapidly? Do invariants preclude some combinations?
5. **Branch coverage:** Have critical true/false targets been tested?
6. **Condition/MC/DC:** Do compound conditions require proving independent effects?
7. **Business context:** Do branches reflect real rules or duplicated/convoluted code?
8. **Priority:** Are early returns, exceptions, and validation ordering part of the committed contract?
9. **Ownership:** Do branches share the same reason to change and the same owner?
10. **Refactoring:** Is guard clause, decision table, Extract Function, Strategy, or keeping as-is appropriate?
11. **Regression:** Are there characterization and boundary/combination/side-effect tests?
12. **Trade-off:** Does reducing the metric actually make the code easier to read, test, and change?
13. **Trend:** Does the hotspot change frequently or cause bugs? Should it outrank a merely high-scoring function?
14. **Quality gate:** Do thresholds have baselines, exceptions, and clear handling, or are they becoming mechanical KPIs?

## Remember

- **Cyclomatic Complexity** estimates independent paths in the control-flow graph; **Cognitive Complexity** focuses on effort to follow the flow; **NPath** reflects path combinations under the tool's calculation model.
- **Branch coverage is not path coverage** and does not prove all condition combinations were checked.
- **Nesting, compound conditions, precedence order, and side effects** can make code hard to understand even when CC is low.
- **Use static analysis to find hotspots**, then read code, verify business rules, check change history, and test before refactoring.
- **Refactor by root cause**: guard clauses, decision tables, named predicates, Extract Function, or Strategy when appropriate; never optimize scores via mechanical fragmentation.
