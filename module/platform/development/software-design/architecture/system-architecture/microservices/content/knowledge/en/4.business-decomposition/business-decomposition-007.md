# Co-Change Analysis to Identify Tightly Coupled Components

## 1. Context and Objectives

When decomposing a system into microservices, sound boundaries do not necessarily match existing packages, database tables, technical layers, or UI feature names. One telling signal is: **which parts of the system consistently have to change together to fulfill a business requirement?**

*Co-change analysis* (also known as *logical/temporal coupling analysis*) mines source-control history to find components that tend to be modified in the same commit, pull request, or work item. Two components that repeatedly change together may share business rules, data, unstable interfaces, or an unclear responsibility. They are candidates to consider keeping close within a single module or service boundary.

Lesson objectives:

- Understand what co-change, *cohesion*, and *coupling* mean.
- Collect a sufficiently reliable change dataset; distinguish Git evidence from actual root causes of change.
- Compute co-change frequency and normalized metrics to compare component pairs.
- Spot tightly cohesive clusters and evaluate candidate boundaries by business semantics and transactions.
- Document architectural decisions along with evidence limitations and follow-up validation via upcoming changes.

**Core note:** changing together is a *signal to investigate*, not a mechanical rule forcing two classes/packages into the same microservice.

## 2. Three Concepts to Distinguish

### 2.1. Cohesion: Parts Inside Share the Same Reasons to Change

A module exhibits good cohesion when its internals serve a clear business capability and typically change for the same group of requirements. For instance, stock checks, reservations, and reservation releases may belong to the same inventory management capability if they protect a shared business invariant.

Cohesion does not require every file to be edited simultaneously. What matters is **a boundary with crisp responsibility, appropriate rules and owned data, where related changes naturally concentrate**.

### 2.2. Coupling: External Parts Get Dragged into Changes

Tightly coupled modules can force a change in A to require edits, tests, or co-deployments in B. For example, altering Payment's data schema may force Checkout to change because both directly share the same persistence model.

Coupling takes several forms:

| Coupling type | Symptom | What to verify |
|---|---|---|
| Business | Two rules frequently change for one requirement | Do they share one invariant or belong to two capabilities? |
| Data | Multiple modules mutate the same table, entity, or transaction | Who should own the data? Can access go through clear contracts? |
| Source code | Changing a shared class/interface breaks many call sites | Is the contract stable? Are internal models over-shared? |
| Runtime | A synchronous flow needs multiple components available simultaneously | What are latency, timeouts, cascading errors, and consistency needs? |
| Deployment | Every change forces releasing multiple units together | Is it due to business boundaries or shared pipelines/releases? |
| Organizational | One PR waits on multiple teams to edit and review | Are ownership and coordination creating bottlenecks? |

### 2.3. Co-Change: Observable Evidence

If A and B appear together across many changes, history shows **modification correlation**. That alone neither proves A causes B to change nor proves they should merge. A repository-wide library upgrade or formatting pass can also create spurious correlation.

Consider three complementary layers of evidence:

1. **Change history:** commits, PRs, issues—which modules are modified together?
2. **Change intent:** which business rule, transaction, model, or interface caused them to change together?
3. **Operational impact:** do they require joint testing, joint deployment, data synchronization, or shared error handling?

## 3. Choosing the Unit and Scope of Analysis

Before computing metrics, explicitly define what gets counted.

The **unit of change** can be:

- **Commit:** easy to extract from Git, yet sensitive to commit habits. One feature may span many commits; squash merges can bundle unrelated edits.
- **Pull request / merge request:** typically closer to a reviewed and deployed unit of change; large PRs may still combine multiple requirements.
- **Issue, ticket, or user story:** closer to business intent; requires reliable links from PRs/commits to tickets.
- **Release:** useful when studying deployment coupling, but too coarse for inferring source-level cohesion.

Pick a consistent definition. For repositories with disciplined PR workflows, **a completed PR** is usually a solid unit for studying business changes; commits remain useful when PR metadata is unavailable.

The **component unit** should start at the module, package, feature, or expected bounded-context level. Starting at individual files creates huge pair counts and noisy micro-edits. You can drill down to classes/files after spotting notable module pairs.

The **observation window** should cover several real release cycles, encompassing both bug fixes and feature work—for example, an initial 3–6 months, compared against recent periods. That timeframe is merely suggestive; slower-changing systems may need longer windows.

Record: analyzed branch, start/end dates, counted change types, valid PR count, file-to-module mapping rules, squashed/cherry-picked commits, and excluded changes.

## 4. Preparing Change History

### 4.1. Gathering Data from Verifiable Sources

You can inspect commit lists and modified files with Git:

```bash
git log --since="2026-01-01" --until="2026-06-30" \
  --format="COMMIT:%H %ad %s" --date=short --name-only
```

Dates are illustrative; use your repository's actual timeframe. The commit line marks a change ID; subsequent paths list files touched in that commit.

For PR analysis, export changed file lists from your PR platform along with PR IDs and linked issues via authorized APIs or internal tools. Keep change-unit definitions clean so you do not accidentally count both a PR and its constituent commits as independent changes.

### 4.2. Normalizing Components

Example mapping:

```text
src/checkout/**            → Checkout
src/payment/**             → Payment
src/cart/**                → Cart
src/inventory/**           → Inventory
src/reservation/**         → Reservation
```

Mapping must reflect the codebase's **actual** structure rather than guessing from class names alone. Track moved or renamed files, or packages serving multiple domains.

Build a table containing at least `change_id`, `component`, date, path, and change reason when available. If one PR modifies 12 files inside `Checkout`, at the component level `Checkout` is counted **only once for that PR**.

### 4.3. Controlling Noise

Changes prone to producing false co-change signals:

- Repo-wide formatting, license-header updates, bulk renames.
- Dependency version bumps, build configuration changes, or code-generator updates.
- File moves or package reorganizations without business changes.
- Auto-generated files, build artifacts, lockfiles, or bulk test-snapshot updates.
- Oversized PRs bundling unrelated requirements.
- Cross-module edits driven by a shared release process rather than business logic.

Do not blindly strip every config, test, or shared-library change: sometimes they reveal genuine coupling. **Tag change reasons**, report both views (all changes and business-only changes), and explain discrepancies.

## 5. Measuring Co-Change Intensity

Assume the observation window has **N** valid changes. Denote:

- `n(A)`: number of changes touching component A.
- `n(B)`: number of changes touching component B.
- `n(A,B)`: number of changes touching both A and B.

### 5.1. Joint Change Count

```text
CoChangeCount(A,B) = n(A,B)
```

This metric is intuitive but biased toward frequently modified components. A pair with 20 joint edits is not necessarily more cohesive than a pair with 8 out of 9 joint edits.

### 5.2. Jaccard Similarity (Symmetric)

```text
J(A,B) = n(A,B) / (n(A) + n(B) - n(A,B))
```

Values lie in **0–1** whenever the denominator is positive. Higher scores indicate a larger share of joint changes relative to the union of both components' changes. For two components with zero changes, Jaccard is undefined—record "insufficient data" rather than arbitrarily assigning 0.

### 5.3. Conditional Co-Change Ratio (Directional)

```text
P(B changes | A changes) = n(A,B) / n(A)
P(A changes | B changes) = n(A,B) / n(B)
```

These two ratios can differ. For instance, most changes in Payment might also touch Checkout, whereas many Checkout edits do not touch Payment. Such asymmetry warrants investigation: Payment may depend on a Checkout model, or feature distribution may simply skew that way.

### 5.4. Avoid Conclusions from Tiny Samples

A Jaccard score of 1 from appearing together in **one** PR carries far less weight than 0.8 across dozens of independent PRs. Report **joint counts, individual counts, and normalized scores together**. You can apply an initial filter such as `n(A,B) >= 3` to build a review shortlist; this is a context-dependent research threshold, not an architectural standard.

When change frequencies differ widely across components, you can additionally examine lift or compare time windows, while still inspecting actual PRs to confirm causality.

## 6. Worked Example with Numbers

An e-commerce system has five components: **Checkout, Payment, Cart, Inventory, Reservation**. The hypothetical CSV below represents 14 changes; each row records a component touched in a change:

```csv
change_id,component
1,Checkout
1,Payment
2,Checkout
2,Payment
3,Checkout
3,Payment
4,Checkout
4,Cart
5,Checkout
5,Cart
6,Inventory
7,Inventory
7,Reservation
8,Inventory
8,Reservation
9,Inventory
9,Reservation
10,Checkout
11,Payment
12,Cart
13,Checkout
13,Payment
14,Inventory
14,Reservation
```

Save this data into `changes.csv`. Measure component pairs using pure Python standard library:

```python
import csv
from collections import Counter, defaultdict
from itertools import combinations

changes = defaultdict(set)

with open("changes.csv", encoding="utf-8", newline="") as stream:
    for row in csv.DictReader(stream):
        change_id = row["change_id"].strip()
        component = row["component"].strip()
        if change_id and component:
            changes[change_id].add(component)

single = Counter()
joint = Counter()

for components in changes.values():
    for component in components:
        single[component] += 1
    for pair in combinations(sorted(components), 2):
        joint[pair] += 1

for (a, b), together in sorted(
    joint.items(), key=lambda item: (-item[1], item[0])
):
    union = single[a] + single[b] - together
    jaccard = together / union
    b_given_a = together / single[a]
    a_given_b = together / single[b]
    print(
        f"{a} + {b}: count={together}, "
        f"J={jaccard:.2f}, "
        f"P({b}|{a})={b_given_a:.0%}, "
        f"P({a}|{b})={a_given_b:.0%}"
    )
```

Each component is counted at most once per `change_id`, even if that change touches multiple files inside the component. The script computes metrics over **already-normalized data** and cannot automatically judge each PR's intent or importance.

Results:

| Component pair | n(A) | n(B) | Joint changes | Jaccard | Initial interpretation |
|---|---:|---:|---:|---:|---|
| Inventory – Reservation | 5 | 4 | 4 | 0.80 | High correlation; inspect stock/reservation invariants |
| Checkout – Payment | 7 | 5 | 4 | 0.50 | Notable link; Payment co-changed with Checkout 4/5 times |
| Checkout – Cart | 7 | 3 | 2 | 0.25 | Present link, weaker than the two pairs above |

These numbers are **illustrative** and must not be cited as real project findings.

### Interpreting the Results Properly

- **Inventory – Reservation:** 4/4 Reservation changes accompanied Inventory. Either both uphold the stock-hold lifecycle together, or they share data requiring synchronization. Open each PR to determine which.
- **Checkout – Payment:** 4/5 Payment changes touched Checkout, whereas only 4/7 Checkout changes touched Payment. Either the contract boundary is unstable, or payment features genuinely span both flows.
- **Checkout – Cart:** two joint edits are insufficient grounds to merge them into one service.

If a single framework-upgrade PR touched all five components, filtering noise could significantly shift pair rankings. Thus, **the matrix prioritizes investigation**, rather than serving as a confirmed bounded-context map.

## 7. From Co-Changing Pairs to Cohesive Clusters

You can construct a **component graph**:

- **Nodes:** modules, packages, or business capabilities.
- **Edges:** pairs appearing together in changes.
- **Edge weights:** Jaccard or another normalized metric, displayed alongside raw joint counts.
- **Time:** compare edge weights across windows to separate long-term coupling from short-term campaigns.

Illustrative graph from the table above:

```text
  Inventory ========= Reservation      J = 0.80
  Checkout  =====     Payment          J = 0.50
  Checkout  ==        Cart             J = 0.25
```

A cluster with dense internal edges and sparse external edges is a **candidate** with strong cohesion. Yet automated clustering can mistakenly group two distinct bounded contexts if they share an awkward model or release pipeline. Use clusters as inputs to workshops with business stakeholders, architects, and code maintainers.

When component counts grow large, plot a Jaccard matrix heatmap and graph, keeping joint change counts visible so tiny samples do not masquerade as strong ties.

## 8. Determining Why Components Change Together

For each significant pair, sample representative PRs across multiple timeframes and read linked issues, diffs, and tests. Classify root causes:

| Observation | Analytical question | Potential remedy |
|---|---|---|
| Co-changing one business invariant | Which rule must hold within one transaction? | Consider keeping inside one boundary or clarifying invariant owner |
| A changes whenever B's DTO changes | Is that DTO a public contract or internal model? | Stabilize contracts, isolate internal models, version as needed |
| A and B both edit the same table | Who truly owns the table and lifecycle? | Define ownership, APIs/events, eliminate cross-boundary writes |
| Co-changing due to a single UI feature | Is this a user journey crossing distinct capabilities? | Keep boundaries independent; coordinate via application workflow |
| Co-changing for a library/build/version bump | Is there a shared business requirement? | Classify as infrastructure impact; do not merge domains |
| Co-deployed even when code is unrelated | Do pipelines or runtimes force joint releases? | Improve CI/CD, tests, and packaging before decomposing |
| Co-edited due to missing tests or mocks | Does runtime interaction actually require tight sync? | Add contract tests; reduce build/test coupling |
| Co-edited due to schema/protocol changes | Can backward compatibility improve? | Introduce contract evolution policies and multi-step migrations |

What matters is not finding the "highest-scoring pair", but determining **whether the reason for change is stable and meaningful for ownership boundaries**.

## 9. Using Findings When Designing Microservice Boundaries

### Step 1: Identify Business Capabilities

Sketch expected bounded contexts using domain language, actors, events, and rules. Only afterward overlay co-change history to stress-test boundary hypotheses. Matching package names do not prove two areas belong to the same domain.

### Step 2: Inspect Invariants and Transactions

For example, if Inventory and Reservation must update atomically to prevent overselling, keeping both under one invariant-owning boundary reduces risk. Conversely, if Reservation is a booking workflow with its own lifecycle accepting eventual consistency, event-based communication with proper compensation may fit.

Never let co-change scores override consistency, idempotency, retry, timeout, or reconciliation requirements.

### Step 3: Evaluate Cross-Boundary Changes

For each candidate boundary, ask:

- How many modules/services must a typical feature touch?
- How many changes require editing inter-service contracts?
- Must teams coordinate lockstep deployments or touch each other's data?
- Can one team take end-to-end ownership of its capability?
- Do synchronous call counts and failure paths erode reliability or inflate latency?

A sound boundary keeps **common changes localized within one capability** while making necessary interactions explicit through contracts.

### Step 4: Weigh Alternatives Against Cost

| Option | Potential benefit | Risk to measure |
|---|---|---|
| Stay in monolith while improving modules | Minimal distributed overhead, improved cohesion | Still shares deployment pipeline unless decoupled |
| Keep high co-change parts in one bounded context | Reduces cross-boundary contract edits | Boundary may bloat if business rules aren't checked |
| Extract independent parts into services | Independent deploy/scale/ownership when genuinely needed | Higher networking, observability, data, and ops complexity |
| Split a high co-change pair into two services | Viable if business contexts are truly distinct | Risk of lockstep edits, version churn, and distributed transactions |

When data and domain analysis remain inconclusive, a **modular monolith with dependency-enforced boundaries** is a valuable learning stage before committing to microservices.

### Step 5: Validate Against Real Upcoming Changes

Trial one or two representative features against the proposed boundaries. Track modified modules, contract updates, review/release lead time, cross-team coordination rate, and bugs introduced. Compare against a baseline for similar work; avoid claiming improvement merely because package layouts look cleaner.

## 10. Common Mistakes

**Treating commit counts as absolute "cohesion".** Frequently edited components naturally accumulate high raw counts. Pair raw counts with Jaccard, directional ratios, and minimum sample thresholds.

**Merging strong edges without reading diffs.** A bulk dependency upgrade can fabricate strong ties. Inspect root causes on representative PRs.

**Using too short a history or incomplete data.** A handful of PRs cannot establish long-term patterns; missing tickets, squashed commits, or file renames skew numbers.

**Equating one PR with one responsibility.** A PR touching UI, API, database, and logging may represent a vertical feature slice spanning multiple bounded contexts.

**Ignoring asymmetry in conditional ratios.** High `P(B|A)` does not imply high `P(A|B)`; check both directions to understand influence.

**Assuming "rarely co-edited" means runtime independence.** Two parts rarely edited together can still have heavy runtime coupling or share an indivisible database transaction.

**Extracting services immediately after analysis.** Service decomposition also depends on ownership, load, release independence, observability, data, security, and cost. Co-change offers one lens, not a substitute for holistic architecture.

## 11. Analysis Reporting Template

```markdown
# Co-change analysis: <system name / period>

Analysis objective:
Data source: <repo, branch, PRs/commits/issues>
Unit of change: <PR or commit or ticket>
Component unit: <module/package/bounded context>
Observation window:
Valid changes counted:
File-to-component mapping rules:
Noise filtering / bulk-change tagging rules:

Notable pairs:
| A | B | n(A) | n(B) | n(A,B) | Jaccard | P(B|A) | P(A|B) |

Representative PRs/issues and root causes of co-change:
- ...

Related business boundaries and invariants:
Data / runtime / deployment dependencies to verify:
Architectural options considered:
Decision or hypothesis to test:
Post-trial evaluation criteria:
Limitations and confounding factors:
Owner / review date:
```

Preserve links to PRs, issues, diffs, and formulas so subsequent analyses can be reproduced over fresh timeframes.

## 12. Practice Exercise

Over six months, a team observes that **Pricing** and **Promotion** were edited together in 15 PRs; Pricing appeared in 20 PRs and Promotion in 18 PRs. Meanwhile, **Pricing** and **Catalog** co-changed in 6 PRs; Catalog appeared in 25 PRs.

1. Compute Jaccard similarity for both pairs. Which pair shows stronger co-change signs?
2. Compute `P(Promotion|Pricing)` and `P(Pricing|Promotion)`; explain the difference.
3. List at least three kinds of PRs that inflate co-change without proving two parts share the same business domain.
4. Formulate five questions regarding invariants, data ownership, and release processes before finalizing boundaries.
5. Propose one small experiment to reduce cross-boundary changes and one metric to verify its effect.

Calculation reference:

- Pricing – Promotion: `15 / (20 + 18 - 15) = 15/23 ≈ 0.652`.
- Pricing – Catalog: `6 / (20 + 25 - 6) = 6/39 ≈ 0.154`.
- `P(Promotion|Pricing) = 15/20 = 75%`; `P(Pricing|Promotion) = 15/18 ≈ 83.3%`.

The Pricing – Promotion pair merits investigation first, though any merge/split verdict still depends on PR semantics and business boundaries.

## 13. Key Takeaways

Co-change analysis turns code-modification history into **quantitative evidence of where changes tend to travel together**. Collect data using a consistent unit, normalize components, filter noise transparently, compute both raw counts and ratios, and read real PRs to pinpoint causes. Good microservice boundaries align with **business capabilities, owned data, transactional invariants, and independent evolution**; co-change helps test and refine those hypotheses.
