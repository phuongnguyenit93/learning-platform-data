# Gathering Evidence from Code, Tests, and Change History

## Learning Objectives

After this lesson, you will be able to:

- Turn vague remarks such as “this function is too long” into **testable hypotheses** about responsibilities and cost of change.
- Gather evidence from **source code, callers, dependencies, tests, and Git history** to evaluate common code smells.
- Distinguish a **smell**, a **proven bug**, and a **contextually reasonable code pattern**.
- Read metrics such as length, complexity, duplication, and change frequency without applying mechanical thresholds.
- Record conclusions, confidence levels, and refactoring directions proportionate to the evidence.

## 1. Diagnostic Mindset: From Gut Feeling to Evidence

A **code smell** is a structural sign in code that leads us to suspect understanding, testing, or changing the system will become difficult. A smell does not automatically equal a bug: code may work accurately today yet easily produce defects when tomorrow's requirements change.

For instance, seeing a 150-line method is not enough to conclude it is a **Long Method needing a fix**. We need to know how many responsibilities the method holds, whether those responsibilities change independently, whether readers must track many states, and whether tests must initialize unrelated systems just to verify a small rule.

Similarly, two similar code snippets may be **Duplicate Code** worth addressing if they represent the same business rule, or two independent rules that happen to share a similar formula.

A useful diagnostic conclusion always answers:

1. **Observation:** where is the specific sign located, at which line/object/flow?
2. **Hypothesis:** which design choice might be creating what risk?
3. **Verification:** what evidence supports and what evidence refutes the hypothesis?
4. **Impact:** during an actual change, where does the team spend effort or easily make mistakes?
5. **Decision:** should we refactor, write more tests, keep monitoring, or intentionally leave it unchanged?

Three evidence sources can be viewed as complementary perspectives:

```mermaid
flowchart TB
    Q["Code smell hypothesis"] --> C["Source code: structure and responsibilities"]
    Q --> T["Tests: behavior and protection level"]
    Q --> H["Change history: actual edit cost"]
    C --> V["Cross-check business context"]
    T --> V
    H --> V
    V --> D{"Is evidence sufficient? "}
    D -->|Yes| R["Choose suitable action and scope"]
    D -->|Not yet| E["Gather more evidence"]
```

This is a process of **evaluating design risk**, not a contest to detect the most warnings.

## 2. Starting from a Testable Hypothesis

Use the following structure to avoid subjective remarks:

> **I suspect [code location] has [code smell] because [observation]. If true, when [change scenario] occurs, we will have to [verifiable consequence]. I will cross-check [code, tests, commits] and test [counter-example].**

Example:

> I suspect the shipping fee rule is duplicated in `CheckoutPricing` and `InvoicePricing`. When the free-shipping threshold changes, two places will likely need updating; missing one will cause checkout totals to differ from invoices. I will find all fee-calculation sites, compare boundary tests, and inspect past policy edits.

This phrasing is better than “duplicated code, must extract now” because it states the **subject, risk, and verification method**.

### Scoping the Investigation

Before searching, define the business question and technical scope:

- Which rule is being checked? Example: *orders reaching the threshold get free shipping*.
- Which inputs and outputs matter? *Subtotal before or after discount? Which regions apply?*
- Which flows consume the outcome? *Checkout, invoices, emails, APIs, background jobs?*
- Which boundaries must hold? *May prices finalized at order placement be recalculated later?*

If business scope is not yet confirmed, finding two similar formulas **does not prove** they should share a single owner.

## 3. Gathering Evidence from Source Code

### 3.1. Finding **Where It Is Defined**, **Where It Is Used**, and **Where Decisions Are Owned**

Do not read only the flagged method; inspect the callers invoking it, the data passing through it, and which component truly owns the rule.

For a fee formula, investigation typically covers:

1. **Calculation sites:** search function names, constants, conditional expressions, or formula variants.
2. **Call sites:** see which flows consume the result, and whether the result is returned or recomputed.
3. **Data ownership:** does the method use internal data or primarily pull data from another class?
4. **Side effects:** does the method make network calls, query the database, write business logs, or send notifications?
5. **Architectural boundary:** is the object a domain entity, DTO, adapter, controller, or orchestration class?

Example exploration commands in **a project with a `src` directory** (adapt paths and keywords to your actual project):

```bash
# Find invocations of the same business operation and hardcoded thresholds.
rg -n 'shippingFee|calculateShipping|500_000|500000' src

# Find where related classes/methods are declared.
rg -n 'class (CheckoutPricing|InvoicePricing)|shippingFee\(' src

# After identifying a specific file, inspect callers and related tests.
```

These commands illustrate **how to gather data**, not observed evidence in any specific repository. String search is a starting point: a policy might be written under another name, stored in configuration, SQL queries, or an external service.

### 3.2. Recording Smell-Related Structure

| Suspected smell | Evidence to look for in code | Follow-up question to ask |
| --- | --- | --- |
| **Long Method** | One method has multiple separately nameable steps; many variables live across branches; computation mixes I/O and state updates | Is this one cohesive algorithm or multiple independent responsibilities? |
| **Large Class** | Clusters of methods sharing little data; many dependency types; class changes for unrelated business reasons | Is this class a “do-everything” component or an intentional facade/orchestrator? |
| **Duplicate Code** | Two places implement the same formula, condition, or processing sequence; different variable names, same semantics | Do both places share the same rule and same reason to change? |
| **Feature Envy** | Method repeatedly fetches fields from another object to enforce that object's rule | Which object owns the behavior? Would moving break layer boundaries? |
| **Shotgun Surgery** | One rule or decision is scattered across multiple files/classes | Is editing multiple files caused by scattered responsibility or valid cross-layer updates? |

Focus on the **path of change**: when a small requirement arrives, what must a developer find and edit? This reveals maintenance risk better than line count alone.

### 3.3. Metrics Are Signals for Prioritizing Reading

| Metric | May suggest | Does not prove by itself |
| --- | --- | --- |
| Lines of Code (LOC), method/class length | Large code area worth inspecting structurally | “Many lines = bad design” |
| Cyclomatic complexity, nesting depth | Many paths needing verification | Every branch is redundant or simplifiable |
| Coupling, dependency count | Component affected by many places | Every orchestration class is poorly designed |
| Duplicate block / clone detection | Syntactically similar segments | Segments share the same business responsibility |
| Fan-out, number of callers or callees | Blast radius of change may be large | A widely used unit must be split |
| Diff size and spread | Change may touch many components | Every multi-file change is Shotgun Surgery |

There is no universal threshold across all architectures, languages, or file types. With every measurement, retain **path, version, component purpose, and reason for comparison**.

## 4. Gathering Evidence from Tests

Source code shows *current structure*; tests show how well we can **observe and protect behavior**. Tests also turn a design risk into a repeatable scenario.

### 4.1. Distinguishing Current Behavior from Required Behavior

Before running or writing tests, distinguish:

- **Current behavior:** what is the system doing in this version?
- **Specified behavior:** what does the product/business owner intend?
- **Test protection level:** which tests actually verify this, and are the assertions strong enough?

If reliable specs are missing, **characterization tests** can capture current behavior to reduce the risk of accidental changes while refactoring. However, characterization tests **do not prove current behavior is right**: a bug can also be accidentally “frozen” by a test.

### 4.2. Choosing Tests by Risk Layer

| Test type | Evidence provided | What may be missed |
| --- | --- | --- |
| **Unit test** of a rule | Outcomes for typical data and edge cases | Integration between components |
| **Integration test** | Whether data flowing through services, DB, APIs, or adapters stays consistent | Uncovered business branches |
| **End-to-end / acceptance test** | User receives expected outcome across the full flow | Root cause of failures can be hard to locate; tests may be slow |
| **Characterization test** | Observed behavior before changing structure | Does not automatically distinguish bugs from valid behavior |
| **Mutation testing** (where appropriate) | Whether assertions catch intentional logic mutations | Does not replace business validation or cover all fault classes |

**Coverage only tells which parts of code executed**; it does not state whether results were properly verified. A test running through a function without asserting the total fee adds little value to a miscalculation suspicion.

When a test fails, record **inputs, expected result, actual result, runtime environment, and version hash**. Do not treat a flaky test as conclusive evidence before determining its stability and root cause.

### 4.3. Focusing on Boundaries and Cross-Flow Consistency

For the illustrative policy “free shipping if order total is **500,000 VND or higher**; otherwise 30,000 VND fee,” an initial test table is:

| Hypothetical order total | Expected fee | Purpose |
| ---: | ---: | --- |
| 0 VND | 30,000 VND | Minimum case within chosen valid range |
| 499,999 VND | 30,000 VND | Just below threshold |
| 500,000 VND | 0 VND | **Exact threshold**, prone to `>` vs `>=` bugs |
| 500,001 VND | 0 VND | Just above threshold |
| 700,000 VND | 0 VND | Order above threshold |

These are **learning assumptions**. In a real system, confirm whether the input value is pre/post discount, regional policies, fee refunds, currency, order-lock timestamp, and rounding rules before fixing expected values.

## 5. Gathering Evidence from Change History

Code shows the *present state*; Git lets us observe *the path changes took*. History helps uncover hotspots, files that frequently change together, and the emergence of duplicated logic.

### 5.1. Read-Only Git Queries for Investigation

Once related files or directories are identified, use the following commands as exploration tools:

```bash
# Commits that touched the relevant area.
git log --oneline -- src/main/java

# Observe filenames appearing together in each commit.
git log --name-only --format='%h %s' -- src/main/java

# Inspect scope and content of a specific commit.
git show --stat <commit>
git show <commit> -- src/main/java

# View history of a specific file.
git log --follow --oneline -- src/main/java/example/CheckoutPricing.java

# Find the most recent commit recording lines in a range.
git blame -L 10,30 -- src/main/java/example/CheckoutPricing.java
```

Replace `<commit>` and example paths with real values. `git blame` shows the last commit touching a line in accessible history; it **does not definitively identify who caused a bug**. `git log` may lack context if the project squashes commits, renames files, cherry-picks, or generates code via tools.

### 5.2. Looking for Evidence of Repeated Changes

Ask a concrete question, such as: *in the last four shipping policy updates, how many times did both checkout and invoicing have to be edited?*

Record by **genuinely related business changes**:

| Change event (illustrative) | Request | Related files | Observation |
| --- | --- | --- | --- |
| A | Add free-shipping threshold | CheckoutPricing, InvoicePricing | Both places implement the rule |
| B | Change flat fee amount | CheckoutPricing, InvoicePricing | Both places update the same value |
| C | Add regional exception | CheckoutPricing, InvoicePricing, ShippingConfig | One rule needs updating in multiple places |
| D | Change invoice display style | InvoiceView | Independent UI change; outside the policy |

**This table is hypothetical data for learning**, not repository history. Across policy changes A–C, both places appeared together three times; this **supports** the suspicion of scattered changes but is not enough by itself to mandate refactoring.

A descriptive ratio can be used:

```text
Co-change ratio within investigation scope
  = Number of times two files changed together for one rule
    / Total number of rule changes examined

Illustrative example: 3 / 3 = 100%
```

This ratio is not an absolute quality metric. A sample of three is too small; groups of files may legitimately change together for API versions, schemas, migrations, and tests. Inspect diff contents and commit reasons instead of only counting filenames.

### 5.3. Reading History Without Confusing Correlation and Causation

- **Frequently modified files (high churn):** worth prioritizing if business risk is high, yet may simply be an actively developed area.
- **Co-changing files (co-change):** a clue for **Shotgun Surgery**, though updating an API and its tests together is completely valid.
- **Repeated bug fixes in the same logic:** may indicate hard-to-follow paths or missing tests, though each bug's root cause must be read.
- **One huge commit:** may include formatting, generated code, or sweeping edits; separate it from small business changes during analysis.
- **Short history:** a new project or sparse commit messages do not give enough evidence to claim “rarely changes” or “stable design.”

Historical evidence is more trustworthy when three points connect: **a business requirement → locations actually edited → observed risk or effort**.

## 6. End-to-End Example: Suspected Duplicate Code and Shotgun Surgery

Suppose an e-commerce application computes shipping fees in two places using the same rule. The Java snippet below is solely for illustrating diagnosis:

```java
class CheckoutPricing {
    static long shippingFee(long totalVnd) {
        return totalVnd >= 500_000L ? 0L : 30_000L;
    }
}

class InvoicePricing {
    static long shippingFee(long totalVnd) {
        return totalVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

**Code observation:** formulas match. **Hypothesis:** two classes hold two implementations of the same policy; when the threshold changes, editing two places may cause divergence. **Unknowns:** does the invoice store the order's finalized value or recompute it; do both functions share the same business definition of `totalVnd` and scope of applicability?

### Step 1 — Ask Questions to Test the Hypothesis

1. Do `CheckoutPricing.shippingFee()` and `InvoicePricing.shippingFee()` always receive **the same definition of `totalVnd`**?
2. Should the invoice show the fee **at order placement time** or under the **current policy**?
3. Is there a third place calculating the fee (email, export, reports, mobile app)?
4. Did historical policy changes typically touch both classes?

If the invoice is allowed to compute under a different policy or represents a different point in time, **do not merge the formulas just because the text matches**.

### Step 2 — Check Boundary Inputs and Consistency

A small JUnit 5 test can express **both expectations per confirmed spec and consistency between the two sites**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ShippingFeeConsistencyTest {
    @Test
    void matchesPolicyAtBoundary() {
        assertEquals(30_000L, CheckoutPricing.shippingFee(499_999L));
        assertEquals(0L, CheckoutPricing.shippingFee(500_000L));
        assertEquals(0L, CheckoutPricing.shippingFee(500_001L));
    }

    @Test
    void invoiceAndCheckoutAgreeForSameInput() {
        long totalVnd = 500_000L;
        assertEquals(
            CheckoutPricing.shippingFee(totalVnd),
            InvoicePricing.shippingFee(totalVnd)
        );
    }
}
```

If someone updates `CheckoutPricing` from `500_000L` to `700_000L` and forgets `InvoicePricing`, the consistency test can catch divergence for appropriately chosen data such as `600_000L`. Yet for input `500_000L`, **both versions could also yield different outputs** after that change. To accurately verify the new policy, **expected values must be updated to match the new requirement**; never treat two functions agreeing with each other as proof they are both right.

When downstream sources use the order's finalized value, integration tests should verify that the invoice and email display **the same stored fee**, rather than recomputing after a configuration change.

### Step 3 — Inspect Diffs and Change History

Find commits that changed shipping thresholds or conditions. For each relevant commit, note:

- Which policy changed; is there a business request or issue explaining it?
- How many places **rewrote the same calculation**? Or were some just display/test updates?
- Was there a follow-up bug or PR fixing a missed location?
- Is one reason for change spreading across unrelated responsibilities?

If the formula in both checkout and invoicing had to be edited repeatedly, the **Duplicate Code** suspicion gains stronger evidence; if the team regularly had to hunt down and update numerous spots for the same requirement, **Shotgun Surgery** is also reinforced.

### Step 4 — Decide According to Confidence Level

| Post-verification finding | Reasonable conclusion | Action to consider |
| --- | --- | --- |
| Both formulas are one policy; commits and tests show drift risk | Well-founded smell | Centralize the policy at one owning point; protect with tests |
| Both formulas belong to two independent policies | Syntactically similar but not necessarily a smell | Keep separate and document the business reason |
| Both places already differ from spec | Confirmed **bug**; possibly accompanied by a smell | Fix behavior to match spec, verify tests; consider refactoring separately |
| Unclear whether invoice uses finalized or recalculated fee | Insufficient evidence | Confirm business rules, inspect callers and stored data before altering structure |

**Refactoring** changes internal structure while keeping external behavior per specification. **Changing the free threshold from 500,000 VND to 700,000 VND** is a requirement change; **consolidating fee logic into `ShippingFeePolicy`** is refactoring. Verify both separately to avoid confusing business bugs with restructuring defects.

## 7. Combining Three Evidence Sources for Five Common Smells

| Hypothesis | From code | From tests | From history | Counter-examples to check |
| --- | --- | --- | --- | --- |
| **Long Method** | One method handles steps of different responsibilities | Testing one rule requires setting up out-of-scope dependencies | Consecutive small changes touch different parts of the same function | Algorithm is long yet cohesive and easy to follow |
| **Large Class** | Clusters of methods/data with low overlap | Tests for one feature always initialize another feature's resources | Class changes for multiple independent request types | Facade/adapter with a clear orchestration role |
| **Duplicate Code** | Multiple implementations of one rule | Edge-case checks risk yielding inconsistent results | Copies frequently edited together or out of sync | Two rules with independent lifecycles |
| **Feature Envy** | Method pulls bulk data from another object to evaluate its rule | Tests must know many internals of the accessed object | Object structure changes trigger logic edits elsewhere | Logic placed outside intentionally due to architectural layer boundaries |
| **Shotgun Surgery** | One decision scattered across multiple spots | Integration fails when one update branch is missed | Many small PRs repeatedly touch the same file group for one rule | Valid multi-layer change (API, schema, UI, tests) |

This table is an **investigation guide**, not a mandate that every smell must simultaneously exhibit all three evidence sources. A design flaw can be very clear even with a short history; conversely, a frequently modified area does not automatically contain a smell.

## 8. Recording Evidence So Others Can Re-Verify

A short record tied to specific files and revisions lets the team discuss **observed facts** instead of impressions.

```text
Suspected issue:
  Duplicate Code in shipping fee calculation

Scope:
  CheckoutPricing.shippingFee, InvoicePricing.shippingFee
  Inspected revision/commit: <revision>

Hypothesis:
  Two places represent the same policy and easily drift on change.

Evidence from code:
  Both methods use the same threshold and formula.
  Need to confirm totalVnd carries identical business semantics.

Evidence from tests:
  Tests exist below/at/above threshold for checkout.
  No integration test found comparing values on invoices.

Evidence from history:
  List relevant commits, diffs, and missed edits if any.
  Not yet checked => record "not checked", do not write "none".

Counter-evidence / limitations:
  Invoices may be required to use the amount finalized at purchase time.

Impact:
  Risk of inconsistent displayed results when policy changes.

Confidence:
  Medium (structure is clear, but business confirmation is missing).

Next step:
  Confirm fee-finalization timing requirement and add integration tests.
  If same policy, choose owner before refactoring.
```

A good record includes **counter-evidence**. If investigation shows the initial suspicion was wrong, update the conclusion. There is no need to defend the initial “smell” label.

### Prioritization Hints

For each issue, weigh simultaneously:

- **Impact:** does a fault here affect money, data, security, or many user flows?
- **Likelihood of recurrence:** is the area frequently modified due to requirement changes or bugs?
- **Confidence:** are clear specs, reliable tests, and code/history evidence available?
- **Intervention cost:** what scope changes, what migrations/integration testing are required, is there risk of introducing new dependencies?

For example, a duplicated pricing rule that recently caused invoice discrepancies usually deserves higher priority than a long method in a rarely used utility that is easy to understand and well tested. **Prioritize by real impact**, not by warning count.

## 9. Common Diagnostic Traps

1. **Concluding from a code snapshot:** high LOC, a duplicate block, or a large class name is only a reason to read further.
2. **Counting files in a commit and calling it Shotgun Surgery:** editing API, schema, UI, and tests can be a completely valid multi-layer change; examine *why* each file changed.
3. **Believing green tests mean zero risk:** tests may miss important branches, lack assertions, or only reflect legacy behavior.
4. **Believing high coverage means good design:** coverage measures execution, not clarity of responsibilities or cost of change.
5. **Using Git blame to assign personal blame:** the last touched line is not necessarily the origin of the issue; history is also affected by reformatting, merges, and squashes.
6. **Merging all similar code snippets:** verify business semantics and reason for change before creating shared functions/policies.
7. **Refactoring before understanding data:** especially dangerous with money, transactions, and historical records; finalized data may not be recalculated under current policy.
8. **Analyzing too long without deciding:** once evidence suffices for a small change with protective tests and acceptable risk, act and evaluate the outcome.

## 10. Practice Exercise

Suppose class `OrderManager` has 900 lines and 35 methods; in the last three promotion updates, each update edited 4–6 files. Overall module coverage is 85%.

**Investigate on your own instead of jumping to a conclusion:**

1. In `OrderManager`, which method groups share data? Which groups change for independent requests? Is there any valid orchestration role?
2. Across the three promotion updates, which files edited **the same rule** and which only updated tests, APIs, or UI?
3. Which branches and assertions does the 85% coverage include? Are there tests for the exact threshold value, multiple coupons, and order returns?
4. What evidence could **refute** suspicions of Large Class, Duplicate Code, or Shotgun Surgery?
5. How would you record **confidence level**, **impact**, and **smallest next step**?

Hint: the numbers 900 lines, 35 methods, 4–6 files, and 85% coverage are **not enough** to decide on refactoring. They help determine inspection order. Read responsibilities, actual diffs, and meaningful tests before choosing a technique.

## Takeaways

When identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy**, or **Shotgun Surgery**, move from **hypothesis → source code → tests → change history → business context → decision**. Code reveals structure, tests establish protected behaviors, and history shows past change costs. All three sources must be interpreted together to choose appropriate refactoring and avoid mechanical edits.
