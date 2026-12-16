# Tracking Files or Modules That Frequently Change Together

A practical symptom of tight coupling is that whenever a team edits one part of the system, they frequently have to edit several other files or modules as well. Those files may not call one another directly, may not live in the same package, and may even belong to different architectural layers. Yet change history shows they routinely appear together in the same commit or pull request.

This phenomenon is called **change coupling** (or co-change): two components tend to be modified within the same unit of change. Tracking it helps uncover hidden dependencies not explicitly represented in the design, locate architectural areas with high change cost, and identify where module boundaries should be reconsidered.

Co-change history is evidence to investigate, not an automatic conclusion that two components must be merged. A pair of files may frequently change together because they genuinely share a business rule; or because the team always updates tests alongside source code, because of a bulk formatting sweep, or because of release procedures. Combine metrics with change content and domain knowledge before making design decisions.

## 1. What Does Change Coupling Tell Us?

Suppose every time the team modifies `OrderService.java`, they also tend to modify `OrderPolicy.java` and `OrderServiceTest.java`. Any of the following situations might exist:

- `OrderService` and `OrderPolicy` co-implement a single business rule whose responsibility is split across two modules. Policy changes force updates to both.
- `OrderServiceTest` is the direct test suite for `OrderService`. Changing both together is normal and likely reflects good testing discipline.
- A large feature request frequently touches all three files at once, without a lasting structural dependency between them.

Looking only at co-occurrence counts will not distinguish these cases. Co-change data answers the question **how often files are modified together**. Reading diffs, commit messages, pull request descriptions, and code structure answers **why they change together**.

Change coupling adds another perspective alongside other analysis methods:

| Analysis method | What does it observe? | What can it miss? |
| --- | --- | --- |
| Source code dependency graph | Imports, calls, type references, and build relationships | Semantic or process dependencies not expressed as direct references |
| Runtime collaboration diagram | Which components invoke or exchange data with which | Changes that must be coordinated despite not sharing a runtime flow |
| Co-change history | Which files or modules are frequently edited in the same commit/PR | Business cause and meaning behind co-occurrence |

For example, two services never call each other directly yet both must be updated whenever order status definitions change. An import graph may not reveal that relationship; commit history can expose the recurring co-change pair. That is a clue to check whether the two services share an unmanaged business contract.

## 2. Gathering Change History From Git

Git records the list of modified files in every commit. That data can serve as an initial source for counting co-occurring file pairs.

For example, inspect non-merge commits over a period of time:

~~~bash
git log --no-merges --since="12 months ago" --format="commit %H" --name-only
~~~

The output contains commit hashes and modified file paths per commit. Changes in a specific commit can be inspected with:

~~~bash
git show --stat --oneline <commit-id>
~~~

Or view a single file's history:

~~~bash
git log --follow --oneline -- path/to/OrderService.java
~~~

`--follow` is useful when a file is renamed, though it tracks only one path at a time. For system-wide reports, handle file renames and moves consistently to avoid treating a file before and after a rename as two unrelated components.

### Choosing the Unit of Change Before Counting

The counting unit directly affects results:

- **Commit:** suitable when each commit typically represents one meaningful change. If one feature is split across many tiny commits, relationships between files may be underestimated.
- **Pull request (PR):** suitable when one PR represents a complete reviewed change. Multiple commits in the same PR are grouped into one unit, helping identify files participating in the same task.
- **Grouping commits by task:** useful when team workflows split a single task across multiple PRs or commits, though reliable metadata is required for grouping.

Do not mix units within the same report. If a report uses commits, a pair of files in the same PR but in separate commits may not count as co-changing. If it uses PRs, files may be counted together even if edited at different stages of feature work.

A few Git commands help inspect data manually before analysis:

~~~bash
# View files in a commit
git diff-tree --no-commit-id --name-status -r <commit-id>

# View change history of a file
git log --oneline -- path/to/OrderPolicy.java

# View file stats of a PR merged into the current branch
git show --stat -m <merge-commit>
~~~

Commands and how PRs are recorded depend on the source-hosting platform and team merge conventions. If the platform exposes APIs or PR reports, PR data often must be fetched separately; plain Git does not always preserve PR boundaries after squashes or rebases.

## 3. Normalizing Data Before Computation

A co-change report is meaningful only when input data is cleaned under consistent rules. Before counting, define:

1. **Time window:** e.g., the last 6 or 12 months. Too short yields sparse data; too long may reflect outdated architecture.
2. **Branch and repository:** pick the main branch or integrated history; avoid double-counting commits present across multiple branches.
3. **Unit of change:** commit, PR, or task group. Explicitly state the choice in the report.
4. **Valid file list:** consider excluding generated files, vendored libraries, build artifacts, bulk snapshots, or lock files if they add noise to the question being studied.
5. **Canonical paths:** normalize path separators, casing per OS rules, renamed paths, and module attribution.
6. **Bulk changes:** flag or separate commits that only format code, update copyright headers, bump versions across the repo, or move directories.

Do not mechanically exclude all test, configuration, or migration files. They can be an important part of change relationships. Retain data needed for the analysis question while tagging file types so readers can filter and interpret accurately.

For instance, if every dependency bump edits `package-lock.json`, that pair has high frequency yet scarcely indicates design coupling between two business modules. Conversely, if a pricing policy change always modifies both `PricingPolicy` and `CheckoutService`, that may signal two responsibilities are scattered.

## 4. Counting File Pairs and Reading Metrics

For each unit of change, form the set of modified files. Then count how many units contain each individual file and how many contain each pair of files simultaneously.

Suppose an illustrative history has these changes:

| Unit of change | Modified files |
| --- | --- |
| C1 | OrderService.java, OrderPolicy.java, OrderServiceTest.java |
| C2 | OrderService.java, PaymentAdapter.java, PaymentAdapterTest.java |
| C3 | OrderService.java, OrderPolicy.java, OrderServiceTest.java |
| C4 | InvoiceService.java, InvoicePolicy.java, InvoiceServiceTest.java |
| C5 | OrderService.java, OrderPolicy.java, OrderServiceTest.java |

In this example:

- `OrderService.java` appears in 4 units of change.
- `OrderPolicy.java` appears in 3 units.
- The two files appear together in 3 units.
- `OrderService.java` and `PaymentAdapter.java` appear together in 1 unit.

Useful metrics include:

**Co-change count:** the number of change units containing both files. This is a raw count, easy to explain, though biased toward frequently modified files.

**Support:** the proportion of change units containing both files out of total analyzed units.

\[
\operatorname{support}(A,B)=\frac{n(A\cap B)}{N}
\]

Where $n(A\cap B)$ is the number of units containing both A and B, and $N$ is the total number of valid change units.

**Directed confidence:** the proportion of times A changes when B also changes. This shows how often B appears when A is edited.

\[
\operatorname{confidence}(A\rightarrow B)=
\frac{n(A\cap B)}{n(A)}
\]

Confidence A → B can differ from confidence B → A because the two files have different change frequencies.

**Jaccard:** the ratio of co-changes to changes involving at least one of the two files.

\[
J(A,B)=\frac{n(A\cap B)}{n(A\cup B)}
\]

Jaccard ranges from 0 to 1. Values near 1 mean the two files regularly appear together in the dataset. Low values indicate they generally change independently.

**Lift:** compares confidence against B's baseline probability of changing. This helps identify pairs co-occurring more often than explained simply by B changing frequently overall.

\[
\operatorname{lift}(A\rightarrow B)=
\frac{\operatorname{confidence}(A\rightarrow B)}
{n(B)/N}
\]

Lift greater than 1 indicates B appears with A more frequently than B's baseline rate in the dataset. With very small observation counts, lift can spike artificially; always inspect raw co-change count and individual file counts alongside it.

### Metric Reading Example

With data C1–C5 above, the pair `OrderService.java` and `OrderPolicy.java` co-occurs 3 times. `OrderService.java` appears 4 times, `OrderPolicy.java` appears 3 times, and there are 5 units of change.

| Metric | Value | Interpretation |
| --- | ---: | --- |
| Co-change count | 3 | Appeared together in three change units |
| Support | 3/5 = 0.60 | 60% of change units contain both |
| Confidence OrderService → OrderPolicy | 3/4 = 0.75 | 75% of edits to OrderService also edited OrderPolicy |
| Confidence OrderPolicy → OrderService | 3/3 = 1.00 | Every edit to OrderPolicy in the sample also edited OrderService |
| Jaccard | 3/4 = 0.75 | Three of four units containing at least one file contained both |
| Lift OrderService → OrderPolicy | 0.75 / 0.60 = 1.25 | Pair co-occurs 1.25x more often than OrderPolicy's baseline rate |

This is merely a small dataset illustrating calculations, not a threshold benchmark for a real project. In real projects, combine a minimum co-change count, confidence or Jaccard, lift, and each file's total change count. A pair co-occurring only twice should not be treated as strong evidence even if calculated ratios are high.

## 5. From File Pairs to Modules and Change Clusters

Analyzing individual file pairs can produce long lists. To spot issues at the architectural level, map file paths to owning modules or components:

| File path | Attributed module |
| --- | --- |
| orders/OrderService.java | Orders |
| orders/OrderPolicy.java | Orders |
| payments/PaymentAdapter.java | Payments |
| billing/InvoiceService.java | Billing |
| billing/InvoicePolicy.java | Billing |

After mapping, recompute co-change counts between modules. For example, if files across `Orders` and `Payments` routinely appear together in PRs, that is a signal to inspect the integration boundary between those two modules.

Results can be visualized as a network:

- Each node represents a file or module.
- Each edge connects two nodes co-occurring in a unit of change.
- Edge weight is the co-change count or a normalized metric such as Jaccard.
- Node clusters with strong edges suggest a group of components frequently changed together.

~~~mermaid
flowchart LR
    subgraph O["Orders Cluster"]
        A[OrderService]
        B[OrderPolicy]
        C[OrderServiceTest]
        A --- B
        A --- C
        B --- C
    end
    subgraph P["Payments Cluster"]
        D[PaymentAdapter]
        E[PaymentAdapterTest]
        D --- E
    end
    A -. "occasionally co-changes" .-> D
~~~

The diagram only illustrates how to read a co-change cluster. In real reports, edge thickness or labels should show calculated weights; do not draw every pair that appeared together once as if they carry equal strength.

When aggregating at the module level, agree on how files are assigned. A shared file might belong to multiple components; assigning it to every module inflates co-change counts. Establish a primary ownership rule, or tag shared files separately so results are interpreted accurately.

## 6. Verify Causes Before Changing Design

A high-scoring pair is a candidate for investigation. Before merging modules, introducing interfaces, or moving code, inspect several representative commits/PRs:

1. Read change descriptions and linked issues or business requirements.
2. Inspect diffs of both files to determine whether they changed for the same rule or merely in the same batch.
3. Check whether one file is a test, fixture, snapshot, generated file, or supporting config for the other.
4. Check whether the co-change repeats across multiple authors, requirement types, and periods, or was concentrated in a single refactor wave.
5. Cross-reference against the source dependency graph, runtime flows, API contracts, and domain model.

Investigation findings can be categorized as follows:

| Possible cause | Signs | Action direction |
| --- | --- | --- |
| Shared business rule | Diffs in both modules repeatedly alter the same policy or invariant | Review policy ownership, module boundaries, and contracts |
| Source code and corresponding test | Test file changes alongside implementation to stay current | Generally desirable; keep tests close to source |
| Shared data contract | Schema or data type updates force multiple parties to change | Manage contract versioning, backward compatibility, and contract tests |
| Repo-wide sweep | Formatting, renames, license headers, or version bumps | Exclude from architectural analysis or tag separately |
| Release workflow | Multiple modules must update in the same deployment | Review release boundaries and independent deployability |
| Planned coordinated work | Same PR without a lasting technical dependency | Check issue/PR and do not automatically alter code structure |

A co-change relationship can be healthy. For instance, implementation and unit tests normally should change together. The goal is not eliminating every edge in the co-change network, but spotting edges that reflect unwanted dependencies or make isolating business changes difficult.

## 7. Turning Analysis Results Into Design Improvements

After verifying the root cause, pick an action matching the problem type:

**If a business rule is fragmented:** identify the policy owner, consolidate related logic inside the appropriate boundary, or expose a clear contract for other parties to consume.

**If two modules co-change due to shared internal data structures:** consider encapsulating data, creating intentional public data types, managing schemas, and preventing parties from depending on each other's storage details.

**If multiple modules co-change due to an unstable API:** define contracts, versions, and compatibility policies; add contract tests to catch consumer-breaking changes.

**If modules co-change only due to deployment coordination:** consider decoupling release schedules, supporting phased compatible rollouts, or redefining service boundaries. There is no need to add abstractions in code if the real cause lies in release processes.

**If co-change is strictly between source and tests:** keep them close together, ensure tests reflect public behavior, and avoid using that metric as evidence of tight coupling.

For example, if `OrderService`, `OrderPolicy`, and `OrderServiceTest` co-change frequently, `OrderPolicy` may be the policy coordinated by `OrderService`. If the policy belongs to the same domain concept and always changes concurrently, consider placing them within the same `Orders` module. If `OrderPolicy` is used by multiple modules, keeping a stable domain contract may fit better than duplicating or moving policy into one caller.

After making changes, continue monitoring metrics over the same scope and calculation rules. Improvement may show up as fewer unexpected cross-boundary co-change pairs, fewer modules edited per requirement type, or confirmation that a frequent pair is intentional. Do not optimize scores blindly; weigh review, testing, deployment costs, and code readability.

## 8. Setting Up Periodic Tracking Reports

A report can be generated periodically, such as monthly or quarterly, with these sections:

| Report section | Content to include |
| --- | --- |
| Data scope | Repository, branch, time window, unit of change, and filters |
| Top file pairs | Co-change count, support, confidence, Jaccard, or lift |
| Top module pairs | Modules tending to change together and related PR/commit counts |
| Change clusters | Groups of frequently co-occurring files with edge weights |
| Evidence | Commit/PR links and representative diff examples |
| Interpretation | Verified causes, open hypotheses, and confidence levels |
| Actions | Owner, planned design or process change, and verification plan |

To compare over time, keep filtering and counting units consistent. If switching from commits to PRs or altering time windows, document it clearly because the baseline changed. A rolling 6- or 12-month window highlights recent trends, while a long-term report identifies persistent structural coupling.

Do not fire automated alerts merely because a pair crosses a threshold. Require minimum observation counts, ignore or tag bulk changes, and bring top pairs to architecture reviews. A number is a signal for review priority; engineering decisions still require causal evidence.

## 9. Limitations and Biases to Keep in Mind

Git history reflects how a team works and records changes. It is not a complete map of every dependency in the system.

- **Same commit does not mean direct dependency.** One PR can bundle unrelated changes for convenient review or release.
- **Different commits do not mean independence.** One change can span multiple commits, or consumers may be updated in another repository.
- **High frequency can come from foundational files.** Config files, shared schemas, or core modules can appear across many changes for unrelated reasons.
- **Renames and file moves break history chains.** Normalize paths and track renames to avoid miscounting.
- **Auto-generated edits add noise.** Generated code, snapshots, and lock files can co-change due to tooling rules.
- **History does not represent the future.** Architecture, ownership, and workflows may have changed; old relationships may no longer hold.
- **Separate repositories hide cross-repo dependencies.** If consumers and providers live in different repos, correlate PR metadata, API versions, or release data.

Therefore, do not impose a universal threshold like “Jaccard above 0.7 is tight coupling”. Meaningful thresholds depend on repository size, change frequency, how the team structures commits/PRs, and data noise. Use thresholds to rank candidates within the same project, then verify with change content.

## 10. Conclusion

Tracking files or modules that frequently change together is a way to detect change coupling from development history. By collecting file lists per commit or PR, normalizing data, computing co-change frequencies, and mapping results onto modules, teams can pinpoint areas where changes repeatedly spread across components.

The value of the analysis lies in verification: reading diffs, understanding business requirements, checking contracts, and determining why things changed together. From there, decide whether to consolidate responsibilities, stabilize contracts, decouple release processes, or leave healthy code–test relationships intact. Re-measuring after improvements helps evaluate whether changes reduced coordination costs and cascading impact.
