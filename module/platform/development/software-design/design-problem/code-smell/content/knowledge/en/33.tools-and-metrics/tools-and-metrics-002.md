# Reading Duplicate Code Detection Results and the Limits of Comparison

> **Chapter:** Tools and Metrics  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibility and maintainability; verify with context, tests, and metrics before choosing an appropriate refactoring instead of modifying code mechanically.

Duplicate code detection tools can find similar code fragments, group them into clones, and calculate duplicated lines or percentages. Such reports are useful for narrowing down **Duplicate Code**, yet they do not answer the most important question: do two similar fragments represent **the same rule and the same reason to change**?

For example, two modules might both check `quantity > 0` because both validate input. Those might be duplicates worth sharing. However, two blocks sharing the syntax `amount * rate` could belong to two different policies: tax calculation and shipping fee calculation. Merging them into a shared helper just because their tokens match can introduce improper coupling.

Conversely, two implementations of the same rule may differ in syntax: one uses `if/else`, while the other uses a mathematical expression or a lookup table. A token-comparison tool may fail to detect this **semantic clone**.

This lesson guides you on reading clone detection reports as a source of evidence. You will distinguish levels of duplication, understand how token/AST/semantic analysis works, interpret metrics, spot false positives and false negatives, and verify using context, callers, tests, and change history before choosing a refactoring.

After this lesson, you will be able to:

- Distinguish Type-1, Type-2, Type-3, and Type-4 clones.
- Understand the differences between line, token, AST, and behavioral comparison.
- Read common fields in jscpd, PMD CPD, or code analysis platform reports.
- Distinguish clone pairs, clone groups, duplicated blocks, duplicated lines, and duplicated lines density.
- Evaluate the impact of line/token thresholds, scan scope, and excluded files.
- Recognize false positives caused by boilerplate, generated code, test fixtures, and syntactically similar structures.
- Recognize false negatives caused by different names, different algorithms, cross-language logic, or detection thresholds.
- Combine reports with owners, reasons to change, churn, defect history, and tests.
- Choose Extract Function, Extract Class, parameterization, strategy, or keeping code separate when semantics differ.
- Establish a baseline and check for new clones in CI without mechanically chasing "zero duplication."

## 1. What Is Duplicate Code and Why Do Tools Need Comparison?

A **code clone** consists of two or more code fragments that exhibit sufficient similarity according to a comparison criterion. That criterion can be text, tokens, syntactic structure, or semantics.

Code can be duplicated in several ways:

- Two blocks are identical line-for-line.
- Two blocks are identical after renaming variables or literals.
- Two blocks have a few statements added or removed while keeping the same overall structure.
- Two blocks are written differently yet perform the exact same function.

A tool must choose a code representation and define **when a fragment is similar enough to report**. Each choice creates different detection capabilities and limitations.

### 1.1. Example of Two Clear Clones

```ts
function calculateStandardFeeA(weightGrams: number): number {
  if (weightGrams <= 0) throw new Error("Invalid weight");
  if (weightGrams <= 1000) return 2500;
  if (weightGrams <= 5000) return 5000;
  return 9000;
}

function calculateStandardFeeB(weightGrams: number): number {
  if (weightGrams <= 0) throw new Error("Invalid weight");
  if (weightGrams <= 1000) return 2500;
  if (weightGrams <= 5000) return 5000;
  return 9000;
}
```

Both functions share the same logic, constants, and condition order. If the standard fee policy changes, both places may need to be updated together. This is a strong Duplicate Code candidate, though you still need to check whether both functions share the same contract, owner, and scope of application.

### 1.2. Example of Syntactic Similarity With Different Semantics

```ts
function isInvoiceTaxable(amountCents: number): boolean {
  return amountCents > 0;
}

function isRefundEligible(amountCents: number): boolean {
  return amountCents > 0;
}
```

Both conditions look identical, yet one asks whether an invoice has a taxable amount and the other asks whether a refund is eligible. If the rules evolve independently, sharing a helper like `isPositiveAmount` may only obscure meaning. Before merging, determine whether this is **the same invariant** or two independent business decisions that happen to share an expression.

## 2. Four Common Clone Levels

A standard classification in code clone research divides clones into Type-1 through Type-4. These labels describe levels of similarity, **not quality scores**, and not all tools detect all four types.

| Type | Description | Example Transformations | Typically Suitable Tools |
| --- | --- | --- | --- |
| **Type-1** | Nearly identical, ignoring whitespace/comment/formatting differences | Indentation, line breaks, comments | Text/token |
| **Type-2** | Same structure, with identifiers/literals/types substituted via normalization rules | `customerId` changed to `userId`, `10` changed to `20` | Token normalization, AST |
| **Type-3** | Similar fragments with some statements added/removed/changed | One copy adds audit logging or validation | Token/AST with similarity threshold |
| **Type-4** | Same functionality/semantics, though syntactic structure may differ significantly | Loop rewritten as map/reduce or different algorithm | Semantic/behavioral analysis, tests, and review |

### 2.1. Type-1: Different Formatting, Same Content

```ts
// Version A
if (order.status === "PAID") {
  return true;
}

// Version B
if(order.status==="PAID"){return true;}
```

A comparator that ignores whitespace and comments can treat both fragments as duplicates. This is usually the easiest type to detect.

### 2.2. Type-2: Renamed Identifiers and Literals

```ts
function canShipOrder(order: Order): boolean {
  return order.status === "READY" && order.weightGrams <= 5000;
}

function canShipParcel(parcel: Parcel): boolean {
  return parcel.status === "READY" && parcel.weightGrams <= 5000;
}
```

Function, variable, and type names differ, but the condition structure is similar. A tool that normalizes identifiers can detect this. However, you must verify whether `Order` and `Parcel` follow the same policy.

### 2.3. Type-3: Clones With Modifications

```ts
function canShipStandard(order: Order): boolean {
  if (order.status !== "READY") return false;
  if (order.weightGrams > 5000) return false;
  return true;
}

function canShipExpress(order: Order): boolean {
  if (order.status !== "READY") return false;
  if (order.weightGrams > 3000) return false;
  if (order.destination === "REMOTE") return false;
  return true;
}
```

Both fragments have similar structure but differ in limits and an extra condition. They might be two closely related policies, or two branches sharing a core piece of logic. A clone report will not tell you which part should be shared.

### 2.4. Type-4: Same Functionality, Different Structure

```ts
function totalWithLoop(values: number[]): number {
  let total = 0;
  for (const value of values) total += value;
  return total;
}

function totalWithReduce(values: number[]): number {
  return values.reduce((sum, value) => sum + value, 0);
}
```

Both functions compute a sum, yet their tokens and ASTs differ. A token-based tool may fail to group them. Detecting semantic clones requires deeper analysis, and even advanced analysis cannot generally prove equivalence across all inputs for arbitrary programs.

### 2.5. Do Not Infer Refactoring Decisions From Clone Type Alone

- Type-1/Type-2 clones often spot syntactic copies easily, yet you still must check responsibilities.
- Type-3 clones may be similar policies with legitimate exceptions; avoid forcing a flag-heavy helper.
- Type-4 clones may offer an opportunity to share an abstraction, but require behavioral tests and specifications.
- Clones in tests may be intentional so each test self-documents its data.
- Clones in generated code should usually be addressed in the generator source, not by editing generated files.

## 3. What Do Tools Compare?

Not every tool reads code the same way. The input representation determines what is detected, speed, accuracy, and how results are presented.

### 3.1. Line/Text Comparison

The simplest method compares text or lines after normalizing whitespace.

**Advantages:**

- Fast and easy to implement.
- Applicable across many file types.
- Good at detecting near-verbatim copies.

**Limitations:**

- Renaming variables can reduce measured similarity.
- Different formatting can cause false differences if normalization is weak.
- Does not understand scope, AST, or semantics.
- May flag repeated comments/templates as duplicate code.

### 3.2. Token Comparison

A lexer converts code into a stream of tokens: keywords, identifiers, operators, literals, and punctuation. The tool can normalize certain tokens and search for long matching sequences.

Example:

```ts
const subtotal = unitPrice * quantity;
const tax = subtotal * rate;
return subtotal + tax;
```

After tokenization, formatting matters less than in text comparison. A tool can normalize identifiers to recognize similar structure despite different variable names.

**Limitations:** a token stream still does not fully understand scope, types, business conditions, or side effects. Two blocks with matching tokens do not necessarily share the same meaning.

### 3.3. AST Comparison

A parser builds an **Abstract Syntax Tree (AST)** representing syntactic structure: functions, conditions, calls, loops, expressions, and blocks. The tool can normalize variable names and compare trees.

ASTs help recognize differently formatted fragments and can detect certain Type-2/Type-3 variants better. However:

- The parser must support the exact language and version.
- Macros, generated syntax, decorators, or language extensions may require special handling.
- Matching ASTs do not imply identical behavior if dependencies, state, or inputs differ.
- Different ASTs can still compute the same functionality.

### 3.4. Program Dependence Graphs and Semantic Analysis

Deeper research approaches compare data flow, control flow, dependency graphs, or behavior. They can help find clones that token matching misses.

However, semantic analysis is often resource-intensive and relies on assumptions about inputs/environment. **No general-purpose tool can prove that any arbitrary pair of programs is behaviorally equivalent.** Therefore, Type-4 reports usually require additional review, specifications, tests, or domain analysis.

### 3.5. Comparison Method Summary

| Comparison Method | Catches Well | Likely to Miss | Cost/Complexity |
| --- | --- | --- | --- |
| Text/line | Verbatim copies | Renaming, reformatting, alternative phrasing | Low |
| Token | Type-1, parts of Type-2/3 | Semantic clones, significantly different structures | Low to medium |
| AST | Similar structures, renaming/formatting | Different algorithms, different structures | Medium |
| Dependency/semantic | Some Type-4 clones | Runtime/environment-dependent behavior | High |
| Test/property-based | Behavioral differences on tested input domains | Ungenerated inputs or weak oracles | Depends on scope |

## 4. Reading a Clone Detection Report

A report may display fields such as:

- **Clone group:** a group of fragments the tool considers similar.
- **Clone pair:** a pair of fragments within a group.
- **File/path:** the path containing the fragment.
- **Start/end line:** line range.
- **Token count:** number of tokens in the fragment.
- **Line count:** number of lines counted.
- **Similarity:** similarity percentage according to the tool's algorithm.
- **Duplicated lines:** number of lines counted as duplicated by the tool.
- **Duplicated blocks:** number of detected blocks.
- **Duplicated files:** number of files containing at least one clone.
- **Threshold/minimum size:** threshold required for a fragment to be reported.
- **Excluded paths:** ignored files/directories.

Field names and calculation rules vary by tool and version. Always read the schema/report documentation of the tool being run and save the configuration alongside the results.

### 4.1. Illustrative Report Example

Mock JSON report:

```json
{
  "cloneGroups": [
    {
      "id": "clone-001",
      "similarity": 100,
      "tokens": 68,
      "fragments": [
        {
          "file": "src/orders/standard-fee.ts",
          "startLine": 12,
          "endLine": 23
        },
        {
          "file": "src/checkout/standard-fee.ts",
          "startLine": 8,
          "endLine": 19
        }
      ]
    }
  ],
  "summary": {
    "duplicatedBlocks": 1,
    "duplicatedLines": 12,
    "duplicatedFiles": 2,
    "totalLines": 840,
    "duplicatedLinesDensity": 1.43
  }
}
```

This is **mock data for demonstrating how to read a report**, not output from a specific repository or tool.

It can be interpreted as:

1. The tool reports one clone group containing two fragments.
2. Both fragments are scored at 100 similarity according to the report's calculation.
3. Each fragment spans about 12 lines per the displayed range.
4. The summary reports 12 duplicated lines out of 840 total lines, roughly 1.43% under the mock calculation.
5. You must still open both code fragments, inspect callers, and determine whether they share the same policy.

Do not conclude "1.43% is bad" or "under 5% is good" without knowing the baseline, language scope, noise level, and project goals.

### 4.2. Clone Groups and Clone Pairs Are Not the Same Number

If a group has three fragments A, B, and C, the pairs can be A-B, A-C, and B-C — three pairs in total. If a group has four fragments, there are six potential pairs. Different tools present groups, pairs, or fragments in their own ways.

Therefore:

- The number of **clone groups** is not the number of copies.
- The number of **clone pairs** can grow rapidly when a pattern appears across many files.
- **Duplicated lines** may be counted by the algorithm rather than summing every line of every fragment.
- Do not arbitrarily add up line counts of individual fragments, as overlapping lines may be counted multiple times.

When comparing two runs, you must use **the same tool, same version, same config, and same metric definitions**.

### 4.3. 100% Similarity Does Not Mean Business Equivalence

A similarity of 100 may only mean the compared tokens/fragments match completely after normalization. It does not prove that:

- Both functions accept the same input domain.
- Both callers share the same authorization.
- Both blocks have the same side effects.
- Both policies share the same owner.
- Both blocks will change together.
- Merging them will reduce coupling.

Conversely, low similarity does not prove they are not semantically duplicated. This is an **algorithmic score**, not a design quality score.

## 5. Understanding Common Metrics

### 5.1. Duplicated Lines

The number of lines the tool considers part of duplicated fragments according to its algorithm and counting rules. Know whether the tool counts lines on one side, all sides, or per clone group; do not assume identical counting rules across tools.

### 5.2. Duplicated Blocks

The number of detected fragments/blocks. A block can comprise a set of lines, tokens, or AST nodes. Changing the minimum size can significantly alter the block count.

### 5.3. Duplicated Files

The number of files containing at least one detected clone. This metric shows how widespread clones are, but not how much critical logic resides in each file.

### 5.4. Duplicated Lines Density

A common ratio is:

\[
\text{Duplicated Lines Density} =
\frac{\text{Duplicated Lines}}{\text{Lines of Code}} \times 100\%
\]

Some platforms use specific metrics and denominators, such as executable/non-comment lines; verify the tool's definition. Do not compare percentages from two platforms if their denominators differ.

Mock example:

- 120 duplicated lines out of 8,000 counted lines.
- Density = 120 / 8,000 × 100% = 1.5%.

If you add 4,000 lines of new non-duplicated code while leaving the 120 duplicated lines untouched, the density drops to 1%. That **does not mean the old clones were resolved**; the denominator simply grew.

### 5.5. Clone Age and Churn

If the system or dashboard supports it, you can inspect:

- How long a clone has existed.
- How many times a clone block has been edited.
- Whether two clones are frequently edited in the same commit.
- Whether one side changed while the other did not.
- Which bugs or incidents relate to the clone.

These signals help prioritize risky clones. A rarely modified duplicate may be less urgent than a frequently changing critical policy block.

### 5.6. Metrics Cannot Replace Context

| Metric | Useful Question | Question the Metric Does Not Answer |
| --- | --- | --- |
| Duplicated lines | How many lines are reported as duplicated? | Should a helper be extracted? |
| Density | What proportion of the scope do clones occupy? | Do the clones cause bugs? |
| Clone groups | How many groups of similar fragments exist? | How many independent policies exist? |
| Similarity | How similar are two blocks according to the tool? | Do they share the same semantics? |
| Churn | Does the block change frequently? | Who owns the contract? |
| Co-change | Do the blocks tend to change together? | Is that correlation bad coupling? |
| Test coverage | Do tests execute this code? | Do tests have sound oracles and cover edge cases? |

## 6. How Do Detection Thresholds Affect Results?

Tools typically offer minimum lines, minimum tokens, or similarity thresholds. Thresholds that are too low create noisy warnings; thresholds that are too high miss clones worth inspecting.

### 6.1. Minimum Lines and Minimum Tokens

A token-based tool may ignore fragments shorter than a threshold. For example:

- `minimum tokens = 20`: shorter fragments may not appear.
- `minimum lines = 5`: fragments under 5 lines may be filtered out.
- Increasing thresholds can make reports show fewer clones even when code has not changed.

Thresholds are **filtering parameters**, not the definition of "harmful duplication." A 4-line block containing a critical security rule may still warrant review; a 40-line boilerplate block may not warrant extracting an abstraction.

### 6.2. Similarity Threshold

A tool may allow grouping fragments whose similarity exceeds a specified percentage. Lowering the threshold usually increases candidates and noise; raising it tightens results while missing modified clones.

Do not compare before/after dashboards if thresholds changed without noting it. A report with fewer clones might only reflect **a changed detection configuration**.

### 6.3. Scan Scope

Results depend on which files are included:

- Source code.
- Test code.
- Generated code.
- Vendor/dependencies.
- Migrations.
- Scripts and configs.
- Languages supported by the tool.

If one run scans generated code and the next excludes it, the metrics no longer share the same scope. Save the command/config and exclusion list so results are reproducible.

### 6.4. Exclusion Does Not Eliminate the Problem

Excluding a directory from scanning makes sense if it contains generated/vendor code. However, excluding all tests, migrations, or a hard-to-handle module just to lower density makes the dashboard look better without reducing risk.

Every exclusion should specify:

- A concrete reason.
- Exact scope.
- An owner/team.
- A review date if it is a temporary exception.
- Assurance that the generator source or another process checks the excluded parts.

## 7. Examples of Running Tools and Reading Results

The following commands are **illustrative examples**. Syntax, options, and report names may differ across installed versions; check `--help` or the documentation for the exact tool in your repository before using them.

### 7.1. jscpd

jscpd detects copy/pasted code across multiple languages/formats, typically using token comparison and supporting multiple report formats. Example:

```bash
# View options for the exact installed version.
npx jscpd --help

# Example run on source; adjust options according to --help.
npx jscpd src \
  --min-lines 5 \
  --min-tokens 50 \
  --reporters console,json \
  --output ./reports/clone-report
```

When reading results:

1. Identify tool version and source scope.
2. Check min-lines/min-tokens and exclusions.
3. Open each fragment within the same clone group.
4. Inspect names, callers, domain owner, and tests.
5. Record a conclusion: same policy, boilerplate, generated, or needs further investigation.

Do not copy commands into CI without verifying options and reporters for the actual installed version.

### 7.2. PMD CPD

PMD CPD (Copy/Paste Detector) runs on languages supported by the installed PMD version. Illustrative example for Java:

```bash
# Verify version and CLI invocation.
pmd --version
pmd cpd --help

# Example configuration scanning Java; check options against installed version.
pmd cpd \
  --minimum-tokens 100 \
  --dir src/main/java \
  --language java \
  --format xml
```

XML reports typically contain files, start/end locations, and related fragments. Use a parser/report viewer to aggregate; do not draw inferences from pair counts without understanding how the tool counts groups.

### 7.3. Code Quality Analysis Platforms

A platform such as SonarQube can present duplication metrics at the project, module, file, or branch level. Detection depends on the language and platform configuration. When inspecting the dashboard:

- Check the specific metric and denominator.
- Distinguish overall code from new code.
- Check which branch/PR was analyzed.
- Verify exclusions and supported languages.
- Open the duplicated blocks list to inspect actual fragments.
- Confirm whether the report uses the same configuration as the baseline.

A duplication percentage on **new code** can help control newly added code without forcing all legacy code to be fixed at once. Still, gates must be set based on context and realistic remediation capacity.

### 7.4. Do Not Combine Metrics With Different Definitions

Suppose jscpd reports 120 duplicated lines and another dashboard reports 1.5% density. You cannot simply divide 120 by the other dashboard's total lines if the two tools count differently. To compare, you need the same scope, same languages, same file types, and same duplicated-line definition.

## 8. False Positives: Reported as Duplicates, Should Not Be Merged

A **false positive during triage** is a candidate flagged as harmful duplication that, upon inspecting context, should not be refactored into a shared abstraction. The tool may have accurately detected algorithmic similarity; the mistake lies in interpreting its meaning.

### 8.1. Boilerplate and Required Structure

Controllers, DTOs, schema mappings, or adapters can repeat structure because a framework or protocol requires it. If each block represents a distinct contract, a shared abstraction can introduce coupling.

### 8.2. Test Fixtures and Assertions

Many tests share similar setup so each test can be read independently. You can share a factory if it reduces repetition without hiding important data; however, not every similar test block should be collapsed into a giant helper.

### 8.3. Generated Code

Code generated from OpenAPI, protobuf, ORMs, or compilers can repeat heavily. This should usually be addressed in the schema, template, or code generator. Editing generated files directly can be overwritten on the next build.

### 8.4. Structurally Similar Switch/Case Branches

Multiple cases may validate, map, or return similarly. Yet if each case is an independent policy likely to evolve separately, a flag-driven helper can make the code harder to read.

### 8.5. Two Domains Sharing a Formula With Different Meanings

`calculateLateFee` and `calculateOverdueInterest` might both compute `principal * rate * days` while differing in units, start dates, rounding, and waiver rules. Do not merge solely because the expression looks identical.

### 8.6. Intentional Copying to Preserve Independence

Some modules need independent implementations to avoid dependencies between bounded contexts, packages, or release cadences. Copying a small snippet can be an intentional trade-off; document the reason and how contracts stay synchronized rather than letting copies drift uncontrollably.

## 9. False Negatives: Duplicated Logic That Tools Miss

A clean report does not mean the system has no Duplicate Code.

### 9.1. Same Logic, Different Names and Structure

One place uses a loop, another uses map/reduce; one uses if/else, another uses a lookup table. Token similarity may be low even though behavior is equivalent.

### 9.2. Rule Duplicated Under Different Literals

One place uses `24 * 60 * 60 * 1000`, another uses `Duration.ofHours(24)`, and a third reads `CANCEL_WINDOW_HOURS` from config. Tools may fail to recognize the same policy.

### 9.3. Clones Across Multiple Languages

A TypeScript backend and a Python worker may implement the same rule. Single-language scanners will not compare across languages.

### 9.4. Clones Masked by Different Wrappers or Helpers

Two blocks call differently named helpers whose underlying implementations hold the same logic. You must trace the call graph and data flow, not just look at local blocks.

### 9.5. Thresholds or Exclusions Filtering Out Candidates

Short snippets, files outside scan scope, generated/excluded directories, or unsupported languages can all be missed.

### 9.6. Historical Clones That Have Diverged

After a refactoring, the code no longer looks syntactically identical, yet two modules still change for the same rule. Commit history, tickets, and bugs can reveal dispersion that current clone detectors cannot see.

## 10. From Clone Candidate to Refactoring Decision

Do not automatically refactor every candidate. For each group, verify four questions:

1. **Semantics:** do both blocks make the same decision on the same input domain and edge cases?
2. **Ownership:** is a single module/team/policy responsible for both?
3. **Change history:** when the rule changes, do both blocks normally need updating together?
4. **Contract:** do callers need differences in errors, authorization, side effects, or versions?

### 10.1. Triage Matrix

| Conclusion | Evidence | Action |
| --- | --- | --- |
| True clone, same policy and owner | Same input semantics, edge cases, and reason to change | Extract Function/Method/Policy |
| Clone with shared core and clear exceptions | Shared core plus a few named differences | Parameterize or Strategy |
| Similar syntax, different domain | Different owners and contracts | Keep separate; document reason |
| Generated/boilerplate | Generator source or protocol template exists | Fix generator/schema or accept |
| Repeated test setup | Similar fixtures, test data needs to remain readable | Small factory, test builder, or keep as-is |
| Insufficient evidence | Missing callers/history/tests | Record candidate; do not refactor yet |

### 10.2. Example: Two Shipping Fee Policies

Before refactoring, two modules both calculate standard fees:

```ts
function feeForCheckout(weightGrams: number): number {
  if (weightGrams <= 0) throw new Error("Invalid weight");
  if (weightGrams <= 1000) return 2500;
  if (weightGrams <= 5000) return 5000;
  return 9000;
}

function feeForOrderSummary(weightGrams: number): number {
  if (weightGrams <= 0) throw new Error("Invalid weight");
  if (weightGrams <= 1000) return 2500;
  if (weightGrams <= 5000) return 5000;
  return 9000;
}
```

If both apply the **standard shipping policy** and share an owner, you can extract a function:

```ts
type ShippingWeight = number & { readonly __brand: "ShippingWeight" };

function calculateStandardShippingFee(
  weight: ShippingWeight
): number {
  if (!Number.isSafeInteger(weight) || weight <= 0) {
    throw new Error("Invalid weight");
  }
  if (weight <= 1000) return 2500;
  if (weight <= 5000) return 5000;
  return 9000;
}
```

Here, the branded type is only an example to distinguish units in TypeScript; a safe constructor/validator should produce `ShippingWeight` values rather than casting external data arbitrarily.

If express shipping has different limits, do not add confusing flags:

```ts
interface ShippingFeePolicy {
  calculate(weightGrams: number): number;
}

class StandardShippingFeePolicy implements ShippingFeePolicy {
  calculate(weightGrams: number): number {
    if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
      throw new Error("Invalid weight");
    }
    if (weightGrams <= 1000) return 2500;
    if (weightGrams <= 5000) return 5000;
    return 9000;
  }
}

class ExpressShippingFeePolicy implements ShippingFeePolicy {
  calculate(weightGrams: number): number {
    if (!Number.isSafeInteger(weightGrams) || weightGrams <= 0) {
      throw new Error("Invalid weight");
    }
    if (weightGrams <= 500) return 4500;
    if (weightGrams <= 3000) return 8000;
    return 14000;
  }
}
```

Both policies can share weight validation if the contract is truly identical, while fee tiers and thresholds remain separate policies. A small pure validator suffices; there is no need to build a generic pricing framework prematurely.

### 10.3. When Parameterization Becomes the Wrong Abstraction

A common misguided merge:

```ts
function calculateShippingFee(
  weightGrams: number,
  express: boolean,
  remoteZone: boolean,
  weekend: boolean,
  fragile: boolean
): number {
  // Many branches across flags.
  throw new Error("Implementation omitted");
}
```

Multiple booleans create hard-to-follow combinations and allow changing one policy to affect another. If variants have distinct semantics and lifecycles, Strategy or clearly named small policies are usually easier to review.

## 11. Verifying With Tests and Change History

### 11.1. Tests Must Have Independent Expectations

Do not merely write tests comparing two functions against each other:

```ts
expect(feeForCheckout(1000)).toBe(feeForOrderSummary(1000));
```

If both are wrong, the test still passes. Verify results against the contract:

```ts
import { describe, expect, it } from "vitest";

describe("standard shipping fee policy", () => {
  it.each([
    [1, 2500],
    [1000, 2500],
    [1001, 5000],
    [5000, 5000],
    [5001, 9000]
  ])("weight %i grams has fee %i cents", (weight, expected) => {
    expect(
      new StandardShippingFeePolicy().calculate(weight)
    ).toBe(expected);
  });

  it("rejects invalid weights", () => {
    const policy = new StandardShippingFeePolicy();

    expect(() => policy.calculate(0)).toThrow("Invalid weight");
    expect(() => policy.calculate(-1)).toThrow("Invalid weight");
    expect(() => policy.calculate(Number.NaN)).toThrow("Invalid weight");
    expect(() => policy.calculate(1.5)).toThrow("Invalid weight");
  });
});
```

Tests cover boundary points and invalid inputs. If a real policy includes zones, service levels, or effective dates, add cases per the contract rather than merely chasing coverage.

### 11.2. Characterization Tests Before Extracting Code

Before refactoring, record outputs and errors of existing active callers. If you discover a bug in one copy, do not silently turn the bug into part of the contract; explicitly distinguish which tests capture intended behavior and which changes are bugfixes.

### 11.3. Git History Reveals Whether Clones Share a Reason to Change

```bash
# Find commits changing an expression or constant.
git log -G "weightGrams|5000|9000" -- src/

# View files changed together in a commit.
git show --stat --oneline <commit>

# Read the diff in the two specific fragments.
git show <commit> -- src/checkout/standard-fee.ts src/orders/standard-fee.ts

# View the most recent commit modifying the current lines.
git blame -L 1,35 -- src/checkout/standard-fee.ts
```

Use history to ask:

- Are both blocks typically edited for the same requirement?
- Has one side been updated while the other was missed?
- Do both blocks belong to the same owner or two bounded contexts?
- Were differences added intentionally over time?
- Do tickets/PRs explain the reason for changes?

Co-change is supporting evidence, not proof of causation. Two files might change together due to formatting, renaming, or migration.

## 12. Which Candidate Should Be Prioritized First?

Not every clone is worth refactoring immediately. Candidates can be ranked using several factors:

| Factor | High Priority When |
| --- | --- |
| **Business impact** | Clone contains pricing, authorization, validation, payment, or safety rules |
| **Churn** | Fragments are modified frequently |
| **Change amplification** | A single policy change requires editing multiple copies |
| **Defect history** | A fragment was previously missed or caused behavioral drift |
| **Ownership** | Copies share a common owner and identical contract |
| **Testability** | Behavior can be locked down before merging |
| **Refactor risk** | Can be changed in small steps with clear rollback |
| **Blast radius** | Clone is used by many callers or critical modules |

A large clone in generated code may be low priority if the generator is well-managed. A small clone in authorization may be high priority due to security risk.

### 12.1. A Simple Decision Table

You can rate low/medium/high for:

- Risk if the two copies diverge.
- Frequency of change.
- Confidence that they share identical semantics.
- Testability.
- Cost and blast radius of refactoring.

Do not sum these into an absolute "quality" score. Use the table to **explain why you choose to act now or defer**, then review with the owner.

## 13. Bringing Clone Detection Into CI Without Metric Gaming

A pipeline can run a clone detector on new code or the entire source tree. The key is keeping configuration stable and reviewing new candidates.

### 13.1. Baseline First, Gate Later

If a legacy repository has many clones, enabling a "zero duplicates" gate can block every PR and create pressure to add arbitrary exclusions. A practical approach:

1. Run the tool and save a baseline.
2. Verify scope, exclusions, and thresholds.
3. Prioritize high-risk clones in the backlog.
4. Track new clones in PRs/new code.
5. Allow exceptions with a rationale, owner, and review date.
6. Periodically review the baseline and config.

### 13.2. Gate on New Candidates, Not Just Overall Density

Overall density can decrease simply by adding more non-duplicated code. A PR can still introduce a critical duplicate while the overall percentage looks better. Therefore, reviews should check:

- Newly added clone groups.
- Duplicated blocks/lines in changed files.
- New clones in sensitive code.
- Candidates skipped under exceptions.
- Config/exclusion changes compared to the baseline.

### 13.3. Avoid Metric Gaming

Practices that make reports look better without reducing risk:

- Raising min-tokens/min-lines solely to hide small clones.
- Excluding entire warning-heavy directories without justification.
- Moving code into fake generated files.
- Splitting a clone into segments shorter than the threshold.
- Adding non-duplicated code to dilute density.
- Addressing only trivial clones while ignoring high-risk policies.

Metrics must be read alongside **contract quality, defect history, and changeability**.

## 14. Common Mistakes When Interpreting Results

### 14.1. Treating 100% Similarity as Mandatory Extraction

Two completely identical blocks might be separate contracts or generated code. Open the code and identify the owner first.

### 14.2. Treating Low Similarity as Zero Duplication

The same rule can be written using different algorithms, syntax, or languages. Rely on history, call graphs, tests, and domain knowledge.

### 14.3. Treating Every Duplicated Line With Equal Weight

A line of boilerplate is not equivalent to a line deciding access rights or fee tiers. Prioritize by impact and reason to change.

### 14.4. Merging Code Just to Reduce Line Count

A generic helper with many parameters/flags can be harder to understand than two separate functions. Refactoring should clarify semantics, not merely shorten files.

### 14.5. Sharing Code Across Bounded Contexts With Wrong Ownership

Two modules may deliberately own separate policies due to differing contracts, versioning, or release cadences. If synchronization is needed, share a **specification/contract** or a clearly owned module rather than importing internal implementations.

### 14.6. Ignoring Tests and Side Effects

Two blocks look syntactically identical, yet one emits an event while the other is pure computation. Extracting a shared helper could trigger side effects where they are unwanted. Compare dependencies, error behavior, and observable effects.

### 14.7. Looking Only at the Summary Report

A summary does not tell you where clones live, what overlaps, what differs, or which callers use them. Open every fragment and examine the full function/context.

### 14.8. Comparing Two Runs With Different Configurations

Different tool versions, language parsers, thresholds, includes/excludes, and denominators make metrics non-comparable. Record configuration and version with every report.

### 14.9. Using a Clone Detector as an Automated Bug Finder

Clone detection finds similarity, not proof of bugs. It produces candidates for humans to investigate, prioritize, and verify.

## 15. Workflow for Reading Reports and Making Decisions

```mermaid
flowchart TD
    A["Run clone detector with recorded config"] --> B["Read summary and scan scope"]
    B --> C["Open clone group and each fragment"]
    C --> D["Identify clone type and comparison method"]
    D --> E["Cross-check callers, owners, contracts, history"]
    E --> F{"Same semantics and reason to change?"}
    F -- "No" --> G["Keep separate or document justified exception"]
    F -- "Unclear" --> H["Add tests, ask owner, check history"]
    H --> E
    F -- "Yes" --> I["Lock down behavior with tests"]
    I --> J["Choose Extract Function, Policy, Strategy, or mapper"]
    J --> K["Refactor in small steps"]
    K --> L["Run tests and detector with same config"]
    L --> M{"Behavior correct and risk reduced?"}
    M -- "No" --> N["Adjust abstraction or rollback"]
    N --> E
    M -- "Yes" --> O["Update baseline/CI and record decision"]
```

### Step 1 — Lock Down Scope and Configuration

Record tool, version, commit, languages, include/exclude rules, thresholds, and reporters. Never begin by comparing two reports generated under different configurations.

### Step 2 — Read the Summary

Inspect duplicated lines, blocks, files, density, and new-code metrics if available. Verify the denominator and the tool's counting rules.

### Step 3 — Open the Fragments

Read the full function/class, imports, callers, and context. Never refactor solely from a short snippet shown in a report.

### Step 4 — Classify the Clone

Identify Type-1/2/3/4 if evidence supports it, while noting how the tool compared them. If uncertain, label it "token clone candidate" instead of guessing Type-4.

### Step 5 — Verify Semantics and Ownership

Compare inputs, outputs, edge cases, errors, side effects, authorization, data ownership, and reasons to change. Ask module owners if the contract is unclear.

### Step 6 — Choose Treatment

Extract a function/policy when the rule is shared; use Strategy when named variants exist; use a parameter object when an input group is meaningful; keep separate when domains/owners differ; fix the generator if code is generated.

### Step 7 — Lock Down Behavior

Write characterization/regression tests with independent expectations, boundary cases, and error behavior. If two copies have diverged, decide the intended behavior before merging.

### Step 8 — Refactor Incrementally and Verify

Migrate one caller/clone group, run unit/integration/contract tests, then re-run the tool with the same config. Review dependencies and API blast radius.

### Step 9 — Update CI and Exceptions

Record the baseline, gate new clones according to team capacity, and document exceptions with owners and rationale. Never use exclusions to hide issues.

### Step 10 — Measure Real-World Outcomes

Track change amplification, bugs from copy divergence, review effort, and changeability. Duplication metrics are one piece of evidence, not the sole objective.

## 16. Practice Exercises

### Exercise A — Two Fragments With 100% Similarity

A report shows two functions with 100% similarity. One is called during checkout, the other during refunds. Should you extract?

*Hint:* Not enough information. Check whether they share the same domain rule, input domain, edge cases, and owner. If refunds follow a separate contract, keep them separate despite identical tokens.

### Exercise B — Density Drops While Clones Stay Unchanged

Duplicated lines remain 200, total lines grow from 10,000 to 20,000, and density drops from 2% to 1%. Has clone quality improved?

*Hint:* Inconclusive. Increasing the denominator lowers the percentage while duplicated line count stays identical. Track absolute counts, new clones, and per-group risk as well.

### Exercise C — Type-3 Clone With an Exception

Two validation functions look alike, except one lets VIP customers exceed the limit. Should you build a helper taking a boolean `isVip`?

*Hint:* Identify the shared policy and named exception. A policy/strategy or separate eligibility step can work; avoid flags that obscure meaning.

### Exercise D — Report Misses a Semantic Clone

A TypeScript backend and a Python worker both enforce a 24-hour cancellation limit, one using milliseconds and the other using Duration. A token detector reports nothing. How should you investigate?

*Hint:* Search by contracts/tickets, call graphs, and tests; check boundaries, timezones, and rounding. Single-language clone detectors are not enough.

### Exercise E — Generated Code Contains Many Clones

A report is dominated by generated API clients. Should they be excluded from scanning?

*Hint:* They can be excluded from source-level metrics if the generator/schema is well-controlled; still inspect generator sources, versions, and contracts. Document exclusions explicitly rather than removing all oversight.

### Exercise F — Minimum Tokens Raised

After increasing min-tokens from 40 to 100, reported clones drop by half. Was a refactoring successful?

*Hint:* No. That is a threshold change. Re-run with the original config to compare against the baseline, or document the measurement change.

### Exercise G — Repeated Test Fixtures

Five tests share 8 lines of setup, yet each test needs explicit data to stay readable. Should you extract a factory?

*Hint:* You can build a factory with clear defaults and overrides, but keep crucial data visible in the test if a helper obscures the scenario. Do not optimize clone metrics by making tests cryptic.

### Exercise H — Two Blocks With Different Syntax

One place uses a loop, another uses reduce, and both compute the same sum. The tool does not flag them. Should they be merged?

*Hint:* Only if they share the same reason to change and an appropriate owner. For trivial calculations, duplication may not justify creating an abstraction.

### Exercise I — High-Churn Clone

Two policy blocks are regularly edited in the same commit and once caused a bug because one site was missed. How should this be prioritized?

*Hint:* This is a strong candidate. Write tests for the shared contract, verify exceptions, extract an owned policy, and migrate callers step by step.

### Exercise J — Low-Similarity Clone Implementing the Same Rule

One function throws an error when expired; another returns boolean `false` when expired. Could they be clones?

*Hint:* They may share the same decision while having different adapter contracts. Extract an eligibility evaluation function returning a result/reason, and let callers map it to throwing or returning a boolean if semantics truly match.

### Exercise K — Cross-Language Clone

A Java service and a Python worker both calculate fees from the same weight table. Can they share source code?

*Hint:* Not necessarily. You can share specifications, test vectors, or a service contract. Do not force a shared runtime/library if deployments and ownership differ.

### Exercise L — CI Blocks a PR Because of Legacy Clones

A PR adds no new clones, yet the whole project still exceeds the density threshold due to legacy code. How should this be handled?

*Hint:* Use a baseline/new-code gate, separate high-risk backlog items, and track exceptions with owners. Do not require unrelated PRs to refactor the entire legacy codebase.

### Clone Report Triage Form

```text
Tool/version:                 Name and version executed
Commit/scope:                 SHA, branch, languages, directories
Configuration:                min-lines, min-tokens, similarity, exclusions
Metric definition:            Duplicated lines/blocks/files, denominator
Clone group/pairs:            ID, fragment count, locations
Clone type:                   Type-1/2/3/4 or unclassified candidate
Comparison method:            Text/token/AST/semantic
Context:                      Callers, owner, bounded context, dependencies
Semantic contract:            Inputs, outputs, errors, side effects, edge cases
Change history:               Churn, co-change, related bugs/incidents
False positive/negative risk: Boilerplate, generated, cross-language, threshold
Decision:                     Extract / parameterize / strategy / keep / investigate
Tests:                        Independent expectations, boundaries, errors, contracts
Post-check:                   Same config, new clones, behavior, caller impact
Exception owner:              Person/team and review rationale
```

## Key Takeaways

**Read clone detection reports as a list of candidates to verify, not a list of mandatory refactoring commands.** Understand whether the tool compares text, tokens, ASTs, or behavior; distinguish Type-1 through Type-4; and interpret fragments, clone groups, thresholds, duplicated lines, and density according to the tool's definitions. Reports can contain false positives from boilerplate, tests, or generated code, and false negatives when the same rule is written with different syntax, in another language, or outside the scan scope. Before merging, verify **semantics, owner, reason to change, callers, side effects, and tests**. Use metrics to prioritize clones with high churn, change amplification, or defect history; keep code separate when contracts differ. A good outcome is **reducing duplicate copies of the same decision without introducing wrong coupling**, not driving the duplication number down to zero.
