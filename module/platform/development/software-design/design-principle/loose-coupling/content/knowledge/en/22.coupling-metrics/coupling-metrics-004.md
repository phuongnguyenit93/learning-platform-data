# Observing History of Files or Modules That Change Together

One sign that two parts of a system may be coupled is that they frequently have to be modified in the same change. For example, whenever shipping fee calculation rules change, the development team also has to update the invoice formatter and the order API. If three parts reside in different modules yet repeatedly appear in the same commits, development history is providing a signal about a relationship between them.

This phenomenon is called **co-change** (or *change coupling*). Co-change analysis examines version history to find files or modules that are frequently modified together. It is a way of observing coupling based on actual change behavior, complementing reading static dependency diagrams or counting imports.

In loosely coupled design, modules should have boundaries that allow changing one responsibility without forcing many unrelated parts to change along with it. Co-change history can help uncover boundaries that fail to reflect how the system actually evolves. However, co-change is a signal to investigate, not automatic proof that the design is wrong. A new feature may legitimately touch multiple modules; tests and source code also commonly change together.

This lesson explains how to collect Git history, identify pairs of files changing together, compute basic metrics, build a module-level co-change map, and use the results to ask architectural questions.

## 1. What Does Co-Change Measure?

Suppose a repository has three files:

- `OrderService.java` handles the order workflow.
- `ShippingPolicy.java` calculates shipping fees.
- `InvoiceFormatter.java` generates invoice content.

Over a period of time, the development team makes the following commits:

| Commit | OrderService | ShippingPolicy | InvoiceFormatter |
|---|---:|---:|---:|
| C1 | Yes | Yes | No |
| C2 | Yes | No | Yes |
| C3 | Yes | Yes | Yes |
| C4 | No | Yes | No |
| C5 | Yes | Yes | Yes |
| C6 | No | No | Yes |

From this history, you can observe:

- `OrderService.java` and `ShippingPolicy.java` changed together in C1, C3, and C5.
- `OrderService.java` and `InvoiceFormatter.java` changed together in C2, C3, and C5.
- `ShippingPolicy.java` and `InvoiceFormatter.java` changed together in C3 and C5.

Each pair has a co-change count. A higher count may indicate that the two files often participate in the same change. Yet looking at absolute counts alone is insufficient: a very active file in history can co-occur with many other files simply because it is edited often.

You must consider each file's individual frequency, shared commit count, commit size, time window, and change context simultaneously.

## 2. Collecting Change History from Git

Git stores commits and the list of changed paths. You can start by inspecting files over a time period:

~~~bash
git log --since="12 months ago" --no-merges --name-status --find-renames
~~~

Meaningful options:

- `--since` limits the analysis time range.
- `--no-merges` skips merge commits to avoid recounting changes already present in branch history, depending on the repository's merge workflow.
- `--name-status` displays change status such as added, modified, deleted, or renamed.
- `--find-renames` helps recognize a renamed file rather than treating it as an entirely new file.

To quickly survey a group of source files:

~~~bash
git log --since="12 months ago" --no-merges --name-only --pretty=format:"COMMIT %H" -- "*.java"
~~~

Output looks like:

~~~text
COMMIT a1b2c3
src/order/OrderService.java
src/shipping/ShippingPolicy.java

COMMIT d4e5f6
src/order/OrderService.java
src/invoice/InvoiceFormatter.java
~~~

This serves as input to build the set of unique files within each commit. A commit modifying the same file through multiple operations should still count that file only once when computing co-change pairs.

For large repositories, use analysis tools or scripts that parse Git output in a clear structure. Avoid analyzing by counting filename lines in formatted output without splitting by commit, as that loses information about which files were changed together.

### Choosing a Meaningful Time Window

A 6- to 12-month window can be useful for continuously developed products, though it is not a default choice for every repository. Pick a period long enough to cover relevant development and release cycles.

- New repositories may require full history.
- Products with seasonality or long release cycles need longer windows.
- A major restructuring may make history before and after the change no longer directly comparable.
- A recently rewritten module may need separate analysis.

Record the start date, end date, analyzed branch, and applied filters so results are reproducible.

## 3. Normalizing Data Before Calculating

A commit does not always correspond to an independent architectural change. A commit might be a small bug fix, repository-wide formatting, dependency upgrades, folder renames, or merging a large branch.

Before calculating co-change, define the unit of observation and filter data appropriately.

### Files That Typically Require Separate Treatment

- Auto-generated files such as generated code, schema output, or client stubs.
- Dependency lock files changing during library upgrades.
- Formatting, linting, or repository-wide configuration files.
- Auto-generated snapshots, fixtures, or test data.
- Documentation files updated in bulk.
- Shared configuration files used by multiple modules.

Do not mechanically strip out all these groups with a blanket rule. A shared configuration file might be a genuine change hotspot; a migration file might reflect important data dependencies. Classify based on your analysis objective and keep a separate tally if needed.

### Handling Oversized Commits

A commit modifying hundreds of files can generate a huge number of pairs. Those pairs do not necessarily have tight coupling; they may simply sit together in a formatting pass or package rename.

You can:

- Set a threshold for maximum files per commit in the primary analysis.
- Label oversized commits and inspect them separately.
- Separate broad refactoring commits from feature commits.
- Compare results before and after excluding outlier commits.

Do not ignore every large commit without recording it. A sweeping change may accurately reflect the cost of an architectural boundary that is hard to change.

### Handling File Renames and Moves

If renames are not recognized, a file's history splits into two identities. Use Git's rename detection and, where necessary, normalize paths to a more stable logical identity. When a file is split into multiple files or multiple files are merged, note the restructuring milestone to avoid misinterpreting the timeline.

## 4. Counting How Often Two Files Change Together

Let:

- `N` be the total number of valid commits in the analysis window.
- `n(A)` be the number of commits modifying file A.
- `n(B)` be the number of commits modifying file B.
- `n(A,B)` be the number of commits modifying both A and B.

The co-change count of pair A and B is `n(A,B)`. You can use this count to rank the most frequently co-occurring pairs.

However, absolute counts are biased toward highly active files. If a file is edited in 80 commits, it has far more opportunities to co-occur with other files than a file edited only 5 times.

Therefore, normalized metrics are needed.

## 5. Using Conditional Probability to Measure Co-Occurrence Strength

A simple metric is the probability of observing B changing given that A changes:

\[
P(B \mid A) = \frac{n(A,B)}{n(A)}
\]

Similarly:

\[
P(A \mid B) = \frac{n(A,B)}{n(B)}
\]

The two values can differ because A and B have different modification frequencies.

For example:

- A appears in 20 commits.
- B appears in 12 commits.
- Both A and B appear together in 8 commits.

Then:

\[
P(B \mid A) = \frac{8}{20} = 40\%
\]

\[
P(A \mid B) = \frac{8}{12} \approx 66.7\%
\]

Interpretation: in the selected history, 40% of commits modifying A also modified B; roughly 66.7% of commits modifying B also modified A. This describes observed history, not a guaranteed forecast that the next edit will touch the other file.

Conditional probability is useful for spotting when one file often accompanies another, though it can be skewed when one file is a frequently edited hotspot.

## 6. Using Jaccard to Compare File Pairs

The Jaccard coefficient compares shared commits against the total number of commits containing at least one of the two files:

\[
J(A,B) =
\frac{n(A,B)}
{n(A) + n(B) - n(A,B)}
\]

With the example above:

\[
J(A,B) = \frac{8}{20+12-8} = \frac{8}{24} \approx 33.3\%
\]

Jaccard ranges from 0 to 1:

- 0: no shared commits.
- Near 1: most commits modifying either file also modify the other.
- 1: both files appear in the exact same set of commits during the observation window.

Jaccard helps compare pairs with different activity frequencies. However, it does not explain why two files change together, and high values can arise from two files always updated together during a shared release process.

## 7. Comparing Against Baseline Frequency with Lift

If B already appears in many commits, A and B appearing together may not be a special signal. You can compare the conditional probability against B's baseline frequency:

\[
Lift(A \rightarrow B) =
\frac{P(B \mid A)}{P(B)}
\]

Where:

\[
P(B) = \frac{n(B)}{N}
\]

Suppose there are 120 valid commits, B appears in 12 commits, A appears in 20 commits, and the A/B pair appears together 8 times:

\[
P(B) = \frac{12}{120} = 10\%
\]

\[
Lift(A \rightarrow B) = \frac{40\%}{10\%} = 4
\]

In this window, B appears alongside A four times as often as B's baseline frequency. High lift is a signal worth inspecting, though if observation counts are very small, conclusions can be unstable. Always inspect lift alongside a minimum co-change count and the observation time window.

There is no single lift or Jaccard threshold that fits every project. Thresholds must be calibrated to repository size, commit density, and investigation goals.

## 8. From File Pairs to a Co-Change Map

Once you have file pairs and weights, you can represent the results as a graph:

- Each node is a file or a module.
- Each edge connects two nodes with sufficient co-change counts.
- Edge weight is the shared count, Jaccard, lift, or a combination of metrics.
- You can filter edges by a minimum observation count to avoid noise.

~~~mermaid
flowchart LR
    A[Order module]
    B[Shipping module]
    C[Invoice module]
    D[Identity module]

    A ---|high co-change| B
    A ---|moderate co-change| C
    B ---|moderate co-change| C
~~~

The graph reveals clusters of modules that frequently change together. If two modules sit far apart in the architecture yet share a strong edge that persists across multiple periods, check whether they share a rule or a changing decision not yet modeled in the right place.

Graphs can be built at two levels:

1. **File-level:** detects pairs of classes, tests, configs, or schemas that frequently travel together.
2. **Module-level:** maps paths to modules and counts commits modifying both modules.

At the module level, a commit touching multiple files within the same module counts that module only once. Without deduplicating, large modules receive inflated weights simply from having many files.

## 9. Computing Co-Change at the Module Level

Suppose a repository has the structure:

~~~text
src/
  orders/
  shipping/
  billing/
  identity/
~~~

A commit modifying three files in `orders` and one file in `shipping` counts as one co-change commit between the `orders` and `shipping` modules, not three.

For each commit, create a set of unique modules:

~~~text
Commit C1:
  changed files:
    orders/OrderService.java
    orders/OrderPolicy.java
    shipping/ShippingPolicy.java

  changed modules:
    orders
    shipping
~~~

Then generate unordered module pairs from that set. The `(orders, shipping)` pair increments only once for commit C1.

You can use a summary table like:

| Module A | Module B | Commits A | Commits B | Shared Commits | Jaccard |
|---|---|---:|---:|---:|---:|
| orders | shipping | 24 | 18 | 12 | 40% |
| orders | billing | 24 | 10 | 4 | 13.3% |
| identity | orders | 8 | 24 | 2 | 6.7% |

These numbers are illustrative only. In a real repository, you need to determine the exact count of valid commits, how files map to modules, and how renamed modules are handled.

A strong edge between two modules does not necessarily mean they should be merged. It can point to an unclear contract, a cross-module business workflow, a missing API capability, or coordinated data changes.

## 10. Distinguishing Legitimate Co-Change from Tight-Coupling Signals

Not every co-change pair is a problem.

### Legitimate Co-Change

- Source code and corresponding tests are normally edited together.
- A module's API and adapter change together to keep the contract aligned.
- A cross-module feature requires intentional coordination.
- Schemas and migrations change together in one pass.
- A business workflow has steps that need synchronized updates.

### Co-Change Worth Investigating

- Two supposedly independent modules where a minor change on one side frequently forces edits on the other.
- Multiple consumers must update whenever a provider's internal implementation changes.
- One module frequently needs to access internal data structures of another module.
- Simultaneous edits repeat even without a cross-boundary business requirement.
- One module has many strong edges to disparate modules, suggesting it may hold too many responsibilities.

To understand a pair, open several representative commits and read the diffs. Ask: did the two parts change together due to a shared business requirement, because the public contract changed, because data is shared, or because one side knows too many details about the other?

## 11. Avoiding False Conclusions from Commit History

Co-change is correlation in historical data. It does not prove causality and does not directly measure runtime dependencies.

Sources of noise include:

- **Commit messages or commit splitting habits:** one change might be squashed into one large commit or split across many small commits.
- **Team conventions:** one team always commits tests and source together; another team separates them.
- **Broad refactorings:** package renames or formatting passes make many files appear together.
- **Hotspots:** a central file changes in many commits and creates edges to many files.
- **Auto-generated files:** generated code changes with schemas and can produce false pairs.
- **Dependency updates:** lock files, build files, and multiple adapters can change together.
- **Merge history:** branch merge strategies can alter observed commit counts.
- **Renames and moves:** file identity fragments if rename detection is inaccurate.
- **Organizational changes:** moving modules, team ownership, or release strategies can make before-and-after history non-equivalent.

Examine multiple time windows and manually inspect prominent pairs. A strong edge over just one week may be a release event; an edge persisting across multiple quarters is more worthy of investigation.

## 12. Analyzing by Time Windows to Spot Trends

Instead of calculating once over full history, split into windows:

- Last 3 months.
- Last 6 months.
- Last 12 months.
- Periods before and after a restructuring.

Comparing helps answer:

- Which module pairs recently started changing together?
- Which edges are growing stronger over time?
- Did a refactoring reduce co-change between two modules?
- Is a new module accumulating dependencies on legacy modules?
- Is a hotspot file skewing repository-wide results?

If an edge weakens after extracting an interface or moving a rule to the owning module, that is a positive signal, though not enough by itself to prove the refactoring succeeded. Combine it with architecture checks, tests, and developer feedback.

## 13. Combining Co-Change with Other Architectural Metrics

Co-change shows which parts tend to be edited together. Other metrics answer different questions:

| Method | Observation | Primary Question |
|---|---|---|
| Static dependency analysis | Imports, calls, package dependencies | Which modules does a module depend on at compile/runtime? |
| Co-change analysis | History of files or modules edited in the same commit | Which parts frequently have to change together? |
| Change frequency | Number of times a file/module changes | Which parts are hotspots? |
| Code ownership | Teams or individuals frequently editing code | Where is change responsibility concentrated? |
| Complexity metrics | Code complexity and size | Which parts are hard to understand or modify? |
| Contract tests | Commitments between providers and consumers | Do changes preserve the contract? |

A module with few imports yet frequent co-change with another module may still be coupled at the business or workflow level. Conversely, two modules with many imports that rarely change together may be communicating over a stable contract.

Using multiple sources of evidence avoids optimizing a single metric in isolation.

## 14. From Co-Change Detection to Design Action

When you see a module pair with high co-change, do not immediately merge or split modules. Follow an investigative workflow:

1. Select pairs with sufficient co-change counts and notable normalized metrics.
2. Read diffs of several representative commits.
3. Classify causes: shared business rule, shared data, API change, test paired with source, broad refactoring, or hotspot.
4. Identify which module owns the changing rule and data.
5. Check whether consumers depend on implementation details or only on the contract.
6. Propose a small change: narrow the API, encapsulate data, move logic to the owning module, add an adapter, or split a responsibility.
7. Write boundary tests before refactoring.
8. Monitor co-change again in the post-change window alongside qualitative assessment.

An example: `orders` and `shipping` change together often because `OrderService` directly reads internal fields of `ShippingPolicy`. You can turn that need into a `ShippingQuotePort` with explicit request/result types so `orders` depends only on the contract. However, if every change request is a business rule spanning ordering and shipping, having both modules change together may be the right behavior.

The goal is reducing unnecessary cascading edits, not forcing co-change metrics down to 0.

## 15. Example of Interpreting Co-Change Results

Suppose across 120 valid commits:

| Statistic | orders | shipping |
|---|---:|---:|
| Commits modifying the module | 24 | 18 |
| Commits modifying both | 12 | 12 |

Then:

\[
P(shipping \mid orders) = \frac{12}{24} = 50\%
\]

\[
P(orders \mid shipping) = \frac{12}{18} \approx 66.7\%
\]

\[
J(orders,shipping) =
\frac{12}{24+18-12} = 40\%
\]

If `shipping` appears in 18/120 commits, its baseline frequency is 15%. Lift in the direction from `orders` to `shipping`:

\[
Lift(orders \rightarrow shipping) =
\frac{50\%}{15\%} \approx 3.33
\]

The results indicate notable co-change between the two modules in the chosen window. The next step is not concluding they must be merged. Inspect the 12 shared commits:

- How many commits changed the contract between the two modules?
- How many commits only changed source and tests?
- How many commits were cross-module features?
- How many commits were migrations or broad refactorings?
- Were there any changes in `shipping` that forced `orders` edits despite an unchanged contract?

Only after classifying causes can you propose design improvements.

## 16. Common Mistakes

- **Using absolute co-change counts:** ignores each file's individual activity frequency.
- **Treating co-change as direct dependency:** two modules can change together because of one business requirement.
- **Counting every filename line:** a file listed multiple times in a commit can be double-counted.
- **Not handling large commits:** repository-wide refactorings or formatting produce batches of false pairs.
- **Not tracking renames:** the history of a single file fragments into multiple nodes.
- **Mixing source and tests:** test-source relationships can obscure actual module pairs needing investigation.
- **Ignoring hotspots:** central files form edges with nearly the entire repository.
- **Picking arbitrary thresholds:** one metric does not have a universal threshold for every project size.
- **Concluding from a short window:** a single release or incident can dominate the results.
- **Merging modules purely because of a strong edge:** can expand responsibility scope and reduce independence.
- **Trying to eliminate all co-change:** cross-module business changes are sometimes necessary and intentional.
- **Using numbers without reading diffs:** loses context and leads to misguided refactorings.

## 17. Practical Workflow

When surveying a repository to find modules that frequently change together:

1. **Choose scope:** define repository, branch, time range, and commit types to analyze.
2. **Collect history:** retrieve commit lists and changed file statuses with rename detection enabled.
3. **Normalize identities:** handle paths, renames, generated files, lock files, and special file groups.
4. **Build per-commit file/module sets:** deduplicate within each commit before generating pairs.
5. **Compute metrics:** shared counts, conditional probability, Jaccard, and lift when data is sufficient.
6. **Filter noise:** flag oversized commits, hotspots, test/source pairs, and sweeping changes.
7. **Build the graph:** display nodes and edges meeting minimum support thresholds.
8. **Read representative commits:** inspect diffs and classify reasons for co-change.
9. **Propose changes:** focus on contracts, data ownership, and module boundaries.
10. **Evaluate after refactoring:** compare before/after windows and inspect dependencies, tests, and change cost.

## 18. Checklist

- [ ] Time range, branch, and commit filters are documented.
- [ ] Merge commits, renames, and sweeping commits are handled intentionally.
- [ ] Each file/module is counted only once per commit.
- [ ] Generated files, lock files, and tests are classified appropriately.
- [ ] Co-change counts are viewed alongside individual change frequencies.
- [ ] Normalized metrics such as conditional probability or Jaccard are included.
- [ ] Lift is used only when observations and baseline frequencies are clear.
- [ ] Module-level aggregation deduplicates files within the same module.
- [ ] Prominent pairs are verified by inspecting actual commit diffs.
- [ ] Legitimate business co-change is distinguished from cascading edits caused by coupling.
- [ ] Results are compared across multiple windows when needed.
- [ ] Refactoring decisions are combined with dependency analysis and boundary testing.

Observing the history of files or modules changing together helps development teams see how the system actually evolves. Co-change counts, conditional probability, Jaccard, and lift highlight pairs worth investigating; graphs and diffs supply context to understand root causes. When used alongside dependency and contract analysis, these signals help teams uncover boundaries that widen change propagation, clarify ownership, and reduce unnecessary coupling while preserving legitimate coordinated business changes.
