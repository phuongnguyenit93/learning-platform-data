# Combining Git History With Code Change Frequency

## Lesson Objectives

A frequently edited file does not necessarily have poor design. It might sit at the core of the product, receive frequent new requirements, or serve as an intentional integration point. Conversely, a rarely modified class can still hide overlapping responsibilities, confusing dependencies, or serious defects. Therefore, **Git history is evidence of how code has changed**, not an automatic verdict on design quality.

The lesson **"Combining Git History With Code Change Frequency"** shows how to use commit history, change frequency, code churn, and co-change to locate areas worth investigating. We will combine these signals with current code structure, business context, tests, issues, and code reviews to verify hypotheses about code smells.

This content belongs to the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibility and maintainability, then select appropriate refactorings based on evidence. Git history helps answer crucial questions: which code areas are touched most often, which files tend to change together, whether changes stay focused on one responsibility or cross many boundaries, and how many places a typical feature addition must edit.

After this lesson, you will be able to:

- Distinguish **change frequency**, **code churn**, **recency**, and **co-change**.
- Use `git log`, `git blame`, `git show`, `git diff`, and `--numstat` to gather change evidence.
- Select time windows, branch scopes, and commit types appropriate to your investigation question.
- Spot hotspots using change frequency and churn while understanding each metric's limits.
- Read co-change to discover groups of files commonly edited in the same change.
- Connect historical signals to Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery.
- Calculate co-change metrics such as support, conditional probability, and Jaccard similarity.
- Filter noise from merges, renames, formatting, generated code, vendor code, and oversized commits.
- Verify hypotheses using current code, tests, issues, reviews, and domain knowledge.
- Write a review conclusion stating evidence, limitations, and appropriate refactoring actions.

## 1. What Does Git History Tell Us?

Git stores snapshots and commit relationships. Inspecting the history of a file or directory reveals:

- How many commits modified the file.
- Whether changes happened recently or long ago.
- Lines added and deleted over time.
- Which other files commonly appear in the same commit.
- Who participated in changes and whether edits concentrate in one group.
- Which areas a business change typically ripples across.
- Whether a code area has a history of bug fixes, rollbacks, or repeated refactorings.

These observations help **pinpoint areas to read deeply**. They do not directly tell you whether code is correct, easy to understand, safe, or affected by a specific smell.

For example:

- A `PricingEngine` has many commits because pricing rules evolve frequently. That may be its legitimate responsibility.
- An `EnrollmentController` gets edited in nearly every enrollment, payment, certificate, and notification feature. That may suggest the controller knows too much or orchestrates too broadly.
- `InvoiceCalculator` and `InvoiceSummary` are routinely modified together. They might share a rule, or simply be updated together as part of the same feature.
- A long function gets edited repeatedly as independent requests keep adding branches. History makes the Long Method hypothesis worth checking, though logic and tests must be read to confirm.

**History shows what change behavior occurred; code and context explain why.**

## 2. Four Concepts Not to Conflate

### 2.1. Change Frequency

Counts the number of commits touching a file or code area within a time window.

Example: `EnrollmentService.ts` appears in 18 commits over 90 days.

High frequency can reflect:

- Volatile business rules.
- A central integration file.
- An API used by many features.
- Overly broad file responsibilities.
- Minor changes forced to touch the same file due to coupling.

Frequency does not reveal how many lines each commit changed or whether risk was high or low.

### 2.2. Code Churn

Code churn is typically estimated as total lines added plus deleted:

\[
Churn = LinesAdded + LinesDeleted
\]

For instance, a commit adding 80 lines and deleting 50 lines has a churn of 130 lines under this calculation. This measures diff volume, not lines of new code surviving long-term.

High churn can come from:

- Major restructuring.
- Renaming or moving files.
- Regenerating code.
- Reformatting an entire file.
- Modifying complex logic.
- A large feature with many requirements.

High churn alone does not imply low quality. Inspect commit types and purposes.

### 2.3. Recency

Recency indicates whether a file was edited recently or has been stable for a long time.

A file with 20 commits over 3 years and zero edits in the past 10 months differs from one with 8 commits in the last 2 weeks. Both may have similar commit counts at different times, yet very different current activity rhythms.

Recency identifies currently active code areas, though it does not prove a smell.

### 2.4. Co-Change

Co-change measures how often two or more files appear together in a commit or a set of changes sharing the same purpose.

Examples:

- `EnrollmentService.ts` and `EnrollmentPolicy.ts` change together in 12 commits.
- `InvoicePdfRenderer.ts` and `InvoiceCsvRenderer.ts` change together in 9 commits.
- `CourseController.ts`, `CourseRepository.ts`, and `NotificationService.ts` change together in feature-addition commits.

Co-change can suggest a change relationship between files. Yet it does not prove one file directly depends on the other; two files might simply be updated together to deliver one feature.

### Quick Comparison

| Metric | Question | Cannot Answer |
| --- | --- | --- |
| Change frequency | In how many commits does the file appear? | Whether each change was large or small |
| Churn | How many lines were added/deleted? | Whether the new code is better |
| Recency | When was the file last modified? | Why the file was modified |
| Co-change | Which files are often edited together? | Whether the relationship is coupling or shared feature |

## 3. Choosing the Right History Scope Before Counting

Results depend heavily on scope selection. Before running commands, specify:

- Which repository and branch are being analyzed.
- Start and end timestamps.
- Whether merge commits are included.
- Whether revert commits are included.
- Scope: single file, package, or whole repository.
- Whether generated/vendor/build outputs are excluded.
- Whether renames are tracked.
- Whether commit history has been squashed or rewritten.

A statement like "the file has 30 commits" means little without knowing whether that is 30 commits on `main`, across all branches, or within 30 days.

### Time Windows

Choose a window matching development cadence:

- 30 days: spot recent churn in products shipping frequently.
- 90 days: balance recent activity with sample size.
- 6–12 months: observe longer-term trends, suited to systems with quarterly/annual business cycles.
- Since a major release: compare before and after an architectural shift.

These are starting suggestions, not mandatory thresholds. For seasonal systems, a 30-day window may miss business spikes occurring once per term.

## 4. Gathering History With Git

### 4.1. Viewing a File's Commit History

```bash
git log --oneline --follow -- path/to/EnrollmentService.ts
```

- `--oneline` displays compact commit summaries.
- `--follow` attempts to trace file renames.
- `-- path` restricts output to that file.

`--follow` has limitations, especially when files are copied, split, or history is rewritten. For broad package changes, check the directory and related commits as well.

### 4.2. Limiting the Time Range

```bash
git log --since="90 days ago" --oneline -- path/to/module
```

You can specify explicit dates instead:

```bash
git log --since="2026-01-01" --until="2026-03-31" --oneline -- path/to/module
```

Dates here illustrate syntax only. When comparing reports, keep timezone, time range, and branch consistent.

### 4.3. Inspecting Which Files Changed per Commit

```bash
git log --since="90 days ago" --name-only --format="COMMIT %h %ad %s" --date=short -- path/to/module
```

This command reveals which files travel together. For automated analysis, parse commit boundaries explicitly; do not just count filename occurrences without accounting for renames/copies listing a file multiple times in one commit.

### 4.4. Counting Lines Added and Deleted

```bash
git log --since="90 days ago" --no-merges --format= --numstat -- path/to/module
```

`--numstat` outputs added lines, deleted lines, and file paths. Binary files show dashes instead of counts. Renames may display new paths or path pairs depending on Git's rename detection.

### 4.5. Inspecting a Single Commit's Changes

```bash
git show --stat --oneline <commit>
git show --format=fuller --find-renames <commit> -- path/to/module
```

Use `--stat` to inspect blast radius; read the diff to determine whether the commit was a feature, bug fix, formatting pass, or refactor.

### 4.6. Checking Who Edited Current Lines

```bash
git blame -w -- path/to/EnrollmentService.ts
```

`git blame` links each current line to the most recent commit modifying it. It is not a tool for assigning personal blame. Someone may merely have applied a patch, merged, or reformatted; original authors may have moved roles. Use blame to locate commits and context, never to rank individuals.

## 5. Counting Change Frequency Consistently

A simple way to count commits touching a file:

```bash
git log --since="90 days ago" --no-merges --format="%H" -- path/to/EnrollmentService.ts
```

The line count is the number of commits in that scope. If you want merge commits included, omit `--no-merges`, but apply the same rule across all files compared.

Counting by directory:

```bash
git log --since="90 days ago" --no-merges --format="%H" -- path/to/enrollment/
```

This counts commits modifying at least one path inside the directory; a commit touching 10 files inside it still counts as one commit. Do not sum per-file touches and call that the package's commit count.

### Two Different Counts

- **Commit frequency per file:** unique commits touching the file.
- **File touch count:** occurrences of the file in change records.

When a commit includes renames or copies, file touch count may differ from unique commits. Reports must specify which definition is used.

### Avoid Miscounting Merges

Merge commits can list many files from integrating branches without representing independent edits to each file. Many analyses pass `--no-merges` to measure regular commits. However, if a team mainly squash-merges or only retains merge commits, stripping merges may discard most data.

Check the repository's Git workflow before choosing filters.

## 6. Calculating Churn and Reading It Properly

For each file within a window:

\[
Churn(file) = \sum Added(file) + \sum Deleted(file)
\]

Example:

| File | Commits Touching It | Lines Added | Lines Deleted | Churn |
| --- | ---: | ---: | ---: | ---: |
| `EnrollmentService.ts` | 18 | 420 | 310 | 730 |
| `EnrollmentPolicy.ts` | 7 | 95 | 40 | 135 |
| `CourseMapper.ts` | 3 | 240 | 220 | 460 |
| `GeneratedClient.ts` | 2 | 2,500 | 2,300 | 4,800 |

`GeneratedClient.ts` has the highest churn, yet may simply be regenerated from a schema. Without classifying generated code, hotspot reports become skewed.

### Absolute vs. Relative Churn

- Absolute churn shows diff volume.
- Relative churn compares against file or module size, though the denominator must be defined carefully.

A 100-line file with 300 churn differs from a 20,000-line file with 300 churn. Still, dividing churn by current LOC has caveats: LOC shifts over time, file splits/merges distort ratios, and generated code destabilizes denominators.

If using ratios, document the formula and when the LOC snapshot was taken. Never compare ratios computed differently.

## 7. Hotspots: Combining Frequency and Churn

A **change hotspot** is an area of code that both changes frequently and experiences substantial change volume within a window. You can start with a matrix:

| | Low Churn | High Churn |
| --- | --- | --- |
| Low Frequency | Relatively stable in window | Infrequent, yet large changes each time |
| High Frequency | Small, frequent edits | Hotspot to prioritize for deep reading |

Hotspots deserve reading first because they absorb heavy development effort. Yet hotspots do not automatically equal code smells.

Examples:

- Frequently regenerated schema files: high churn, not a design hotspot needing refactoring.
- Frequently updated feature-flag config files: high frequency may be intentional.
- A class handling many policy types and constantly changing for diverse requests: high frequency and churn reinforce a Large Class hypothesis.
- A module with recurring bugs in the same area: history reveals a risky hotspot needing tests and deep investigation.

### A Simple Screening Score

You can rank using two normalized signals:

\[
HotspotScore = NormalizedFrequency \times NormalizedChurn
\]

This formula is only a sorting aid for reading priority, not a standard quality metric. If one factor is zero, the score becomes zero even when a file had one massive edit; hence, keep separate top-frequency and top-churn lists as well.

Do not impose universal thresholds. Use percentiles within the same repository and window, then verify against diff contents.

## 8. Co-Change: Finding Files That Routinely Change Together

Suppose across 40 enrollment-related commits:

- `EnrollmentService.ts` appears in 20 commits.
- `EnrollmentPolicy.ts` appears in 15 commits.
- Both appear together in 12 commits.

We can compute:

\[
P(B|A) = \frac{CoChange(A,B)}{Changes(A)}
\]

In this example:

\[
P(Policy|Service) = \frac{12}{20} = 0.60
\]

Meaning 60% of commits touching `EnrollmentService.ts` also touched `EnrollmentPolicy.ts` within the selected dataset.

This is a change-coupling signal. It does not prove one file calls the other or that the two files should be merged.

### 8.1. Support

\[
Support(A,B) = \frac{CoChange(A,B)}{TotalCommits}
\]

Support shows what fraction of all inspected commits contain both files together. If support is very low, the pair may only have changed together once during a migration.

### 8.2. Conditional Probability

\[
P(B|A) = \frac{CoChange(A,B)}{Changes(A)}
\]

Measures the fraction of commits touching `A` that also touch `B`. The reverse direction can differ:

\[
P(A|B) = \frac{CoChange(A,B)}{Changes(B)}
\]

If `A` appears in 20 commits, `B` in 4 commits, and both together 4 times:

- `P(B|A)=4/20=0.20`
- `P(A|B)=4/4=1.00`

Every change to `B` accompanies `A`, whereas most changes to `A` do not require `B`. `B` may have stronger change dependence on `A` than vice versa.

### 8.3. Jaccard Similarity

\[
J(A,B) =
\frac{CoChange(A,B)}
{Changes(A)+Changes(B)-CoChange(A,B)}
\]

Jaccard measures the intersection of two commit sets divided by their union.

With `A` having 20 commits, `B` having 4 commits, and 4 shared commits:

\[
J(A,B)=\frac{4}{20+4-4}=0.20
\]

Jaccard is useful when comparing file pairs with differing frequencies, though it remains sensitive to time windows and commit grouping.

## 9. Example: Reading Co-Change Without Jumping to Conclusions

Suppose history shows:

| File A | File B | Commits A | Commits B | Co-Change | P(B\|A) |
| --- | --- | ---: | ---: | ---: | ---: |
| `EnrollmentService` | `EnrollmentPolicy` | 20 | 15 | 12 | 0.60 |
| `CourseController` | `NotificationService` | 18 | 9 | 7 | 0.39 |
| `InvoicePdfRenderer` | `InvoiceCsvRenderer` | 10 | 8 | 6 | 0.60 |
| `UserProfile` | `BuildConfig` | 12 | 3 | 2 | 0.17 |

Hypotheses to form:

- Service and policy change together because enrollment policy is coordinated at the service. That could be reasonable, or the service may contain policy logic.
- Controller and Notification change together when adding course features. Could be legitimate workflow coordination, or the controller knows too much.
- Both renderers change together either because output formats share rules, or because every added field forces editing two copies.
- `UserProfile` and `BuildConfig` appearing together may come from large release commits; do not infer coupling.

Co-change helps ask sharper questions. **Only reading diffs and context answers them.**

## 10. From Co-Change to Shotgun Surgery

Shotgun Surgery occurs when a single business change forces many small, scattered edits. Git history helps surface this pattern:

- Commits sharing one purpose routinely touch many packages.
- Small features repeat the same group of files across releases.
- One business rule gets modified across multiple implementations.
- Changing an enum or status forces updates across many caller switches.
- One API change forces edits across many adapters, mappers, and controllers.

For example, every time a new enrollment status is added, the team edits:

```text
EnrollmentStatus.ts
EnrollmentService.ts
EnrollmentController.ts
PaymentAdapter.ts
NotificationHandler.ts
CertificateService.ts
EnrollmentReport.ts
```

If this happens because multiple boundaries genuinely need to handle the status, it is not necessarily a smell. Yet if the same mapping or validation logic is repeated in multiple spots, co-change history strengthens the Shotgun Surgery or Duplicate Code hypothesis.

### How to Verify

1. Select commits for the same kind of requirement rather than lumping arbitrary commits together.
2. Record modified files and packages per commit.
3. Group commits by feature/issue.
4. Check whether a recurring file cluster appears across similar requests.
5. Read diffs to confirm whether the same rule is being copied.
6. Inspect API boundaries and file ownership.
7. Propose a shared abstraction or owner only when semantics are truly shared.

## 11. Connecting to Long Method

Git history can expose a function that keeps growing:

- The same method appears in many feature commits.
- Each change appends another conditional branch.
- Multiple unrelated issues edit the same method.
- A bug fix in the method breaks/updates multiple disparate test cases.
- Diffs show validation, pricing, formatting, and persistence coexisting inside one method.

This is a signal to inspect for **Long Method**.

### Verification Steps

- Read the current method and identify sections with distinct purposes.
- Check what kinds of logic recent commits added.
- Group edits by business reason: validation, policy, mapping, I/O, formatting.
- Determine whether the method has multiple independent reasons to change.
- Check whether tests can verify pieces of logic without assembling the entire workflow.

If sections exhibit low cohesion, consider Extract Method, Extract Class, or extracting a domain policy. If a method is long yet implements a linear, stable, well-tested algorithm, length alone is insufficient for refactoring.

## 12. Connecting to Large Class

A class can become a hotspot because it concentrates changes from distinct business groups.

Historical signs:

- Commits from diverse issue/feature categories edit the same class.
- Contributor count on the class exceeds peers in the same package.
- Churn recurs across separate groups of methods/fields.
- A single release requires editing unrelated parts of the same file.
- The class is routinely touched for pricing, enrollment, notification, and reporting changes.

### Verifying in Code

- Group methods by reason to change.
- Check which fields are used by which method groups.
- Identify collaborators and dependencies leaning toward distinct capabilities.
- Check whether the class exposes multiple public APIs serving unrelated consumers.
- Use test coverage and call sites to determine real boundaries.

If multiple method groups own distinct data and invariants, consider Extract Class or splitting services by capability. If the class is an intentional facade, frequent updates may be its rightful role.

## 13. Connecting to Duplicate Code

Co-change is a strong signal for finding duplicated logic:

- Two similarly named or structured files are edited together across commits.
- A bug fix is applied nearly identically in multiple locations.
- A new field must be added across multiple mappers or formatters.
- Tests change simultaneously because one rule lives in multiple implementations.

Yet high co-change does not prove duplicated code. Two modules may need updating together due to a shared contract.

### Verification Steps

1. Use diffs to locate similar logic blocks.
2. Compare conditions, operation ordering, and edge cases.
3. Confirm whether they share business meaning or only syntax.
4. Check bug-fix history: when copy A had a bug, was B fixed too?
5. Check whether tests share expectations or intentionally diverge.
6. If semantics are shared, consider Extract Function/Module or a shared policy.
7. If semantics have diverged, keep them separate and document why.

Never build an abstraction solely because two snippets look alike. A bad abstraction can force two independent rules to change in lockstep.

## 14. Connecting to Feature Envy

Feature Envy occurs when a method in class `A` constantly reads data or calls behaviors of class `B` to perform work primarily belonging to `B`.

Git history does not directly count accessed fields, yet it can hint at it:

- A method in `A` changes whenever `B`'s data structure changes.
- Commits editing `B` regularly drag along edits in `A` around the same logic.
- A group of methods in `A` exhibits high co-change with model or policy `B`.
- Bug fixes for `B`'s rules keep landing inside `A`.

### Verification

- Count/inspect the fields and methods of `B` that `A`'s method uses.
- Determine who owns the invariants and data.
- Check whether the method merely forwards calls or genuinely holds policy.
- Check whether other consumers need that logic.
- Consider Move Method or placing behavior in an appropriate domain service/policy.

Co-change between `A` and `B` may merely reflect one feature updating both. Move the method only if ownership and cohesion support it.

## 15. Connecting to Inappropriate Intimacy and Dependencies

If two classes constantly change together, check whether they know too much of each other's internals:

- `A` reads `B`'s private state through numerous getters.
- `B` accepts the entire `A` object when it only needs an ID or value.
- Two modules share many internal types.
- Changing one field of `B` breaks/modifies many callers.
- Public APIs expose implementation details.

Co-change history can point to leaky boundaries, though you must read imports, APIs, call sites, and ownership. Multiple classes inside one aggregate changing together around shared invariants can be sound design.

## 16. Distinguishing Coupling Co-Change From Feature Co-Change

This is one of the most common misinterpretations.

### Coupling Co-Change

- Two files change together across different kinds of features.
- Editing file `A` regularly forces logic adjustments in `B`.
- Diffs show `B` duplicating or compensating for `A`'s implementation.
- Both files share many direct dependencies or mutable state.
- Even tiny commits must touch both.

### Feature Co-Change

- Two files are edited together for one cross-layer use case.
- A feature commit adds an API in `A` and its consumer in `B`.
- Both files maintain clear boundaries and communicate via a stable contract.
- They do not necessarily change together when other features change.
- A commit is only large because the team bundled related tasks.

Use issues, pull requests, commit messages, and diffs to tell them apart. A 20-file commit for a major feature does not equate to 20 tightly coupled files.

## 17. Analyzing History by Purpose-Grouped Commits

Rather than computing co-change over raw commits, group by:

- Issue/ticket IDs in commit messages.
- Pull requests or merge requests.
- Feature flags/feature branches.
- Change category: bug fix, feature, refactor, migration.
- Releases or deployment milestones.
- Changes sharing the same business trigger.

Example:

| Request Group | Files Modified | Observation |
| --- | --- | --- |
| Add `WAITING` status | Service, policy, API mapper, tests | Need to verify status contract |
| Fix PDF rounding bug | PDF renderer, money formatter, tests | Formatting logic may be shared |
| Update email template | Template, notification adapter | Co-change may be legitimate |
| Add tenant limit | Enrollment policy, tenant config, controller | Need to clarify policy ownership |

If the repository lacks issue IDs or PR metadata, commit messages alone may not group accurately. Note low confidence rather than fabricating intent.

## 18. Useful Git Commands During Investigation

### History and Frequency

```bash
git log --since="90 days ago" --no-merges --oneline -- path/to/file
git log --since="90 days ago" --no-merges --format="%H" -- path/to/file
git log --since="90 days ago" --name-only --format="COMMIT %h %s" -- path/to/module
```

### Churn

```bash
git log --since="90 days ago" --no-merges --format= --numstat -- path/to/module
```

### Tracking Rename History

```bash
git log --follow --find-renames --oneline -- path/to/file
```

### Viewing Blame and Diffs

```bash
git blame -w -- path/to/file
git show --stat --find-renames <commit>
git diff <base>..<head> -- path/to/module
```

### Finding Bug- or Feature-Related Commits

```bash
git log --all --grep="ENROLLMENT-" --oneline
git log --since="90 days ago" --author="developer@example.com" --oneline
```

Filtering by author can aid technical history tracing, but never use it to evaluate personal productivity or skill. Author info varies across emails, bots, squash merges, and Git config.

## 19. Reading Commit Messages, Issues, and PRs Alongside Diffs

Short commit messages rarely explain root causes. When a file is a hotspot, sample representative commits:

- Highest-churn commit.
- Commit touching the file alongside many packages.
- Commit fixing a recurring bug.
- Most recent commit.
- Commit introducing an important behavioral change.
- Commit performing a major refactor or rename.

For each commit:

1. Read subject and body.
2. Locate linked issues/PRs if available.
3. Read the diff, not just `--stat`.
4. Classify purpose: feature, bug fix, refactor, formatting, generated update.
5. Check which tests were added/modified.
6. Check whether similar edits occurred in other files.
7. Record a hypothesis and confidence level.

A "fix enrollment" commit may edit multiple files because the contract genuinely spans layers. Only when repeated small edits update the same rule across multiple places do you gain strong grounds to suspect Shotgun Surgery or Duplicate Code.

## 20. Filtering Noise So Numbers Do Not Mislead

A Git report needs exclusion or classification rules:

- **Generated code:** schema/API-generated files show massive churn yet hold no handcrafted design logic.
- **Vendor/dependencies:** external code updated by version bumps.
- **Formatting:** whitespace, lint, or formatter sweeps can touch many files.
- **Rename/move:** inflates churn or frequency if rename detection is inconsistent.
- **Mass migration:** wide-scale renaming of APIs, import paths, or schemas.
- **Merge commits:** may reflect branch integration rather than independent code edits.
- **Release/version files:** updated routinely by release automation.
- **Snapshot/golden files:** large diffs reflect changed outputs; check the generator source.
- **Lockfiles:** churn reflects dependency resolution, not domain smells.

Do not exclude all of these blindly. Sometimes a mass migration or generated contract is precisely what needs analyzing. Keeping classification tags lets you inspect reports both before and after filtering.

## 21. Time Windows and Conclusion Confidence

Numbers shift when windows shift:

- 30 days may highlight an actively built feature.
- 90 days may reveal files co-changing across multiple sprints.
- 12 months may surface annual business cycles.
- Full history may be skewed by early project scaffolding or old migrations.

A pair changing together 3 times out of 3 total commits shows 100% conditional probability, yet the sample is tiny. Always report **both the ratio and observation counts**.

Example:

| Co-Change | P(B\|A) | Interpretation |
| ---: | ---: | --- |
| 2/2 | 100% | High ratio, yet only two observations |
| 12/20 | 60% | More observations; read commit intent |
| 1/40 | 2.5% | Rare co-change in this window |
| 0/3 | 0% | No co-change seen; does not prove zero dependency |

Never rank smells by percentage alone. Include denominator, commit count, and time window.

## 22. Analyzing by Package and Responsibility

File-level counts can miss spreading changes. Aggregating by package reveals boundaries:

- Commits touching the package.
- Package churn.
- Unique files modified per commit.
- Packages co-changing in feature commits.
- Central files frequently appearing alongside many packages.
- File clusters with high co-change yet no clear contract.

Multiple files inside one package edited in the same commit can indicate good cohesion if they jointly implement one use case. If a small change routinely edits multiple packages with different owners, inspect dependency direction and API boundaries.

### Package Co-Change Matrix

| Package A | Package B | Co-Changing Commits | Review Question |
| --- | --- | ---: | --- |
| enrollment | payment | 14 | Who owns the workflow and state? |
| course | notification | 9 | What data does Notification need from Course? |
| report | invoice | 7 | Is formatting or mapping logic duplicated? |
| auth | every-feature | 22 | Is this a shared security boundary or broad coupling? |

Package names and counts are only starting points. Inspect individual commits to rule out releases, migrations, or large features.

## 23. Combining Git History With Code Structure and Tests

History does not replace static analysis or tests. A diagnostic workflow should combine:

| Evidence Source | Shows | Example Question |
| --- | --- | --- |
| Git history | How code has changed | Which files are continuously edited? |
| Diffs | Content of edits | Is a rule copied across multiple sites? |
| Static analysis | Current structure | How are method length, coupling, and complexity? |
| Call/import graphs | Dependency relationships | Which callers know internal details? |
| Unit/contract tests | Protected behavior | Which outcomes lack tests? |
| Defect/incident history | Past failures | Does the hotspot suffer recurring bugs? |
| Issue/PR reviews | Intent behind changes | Did files change together for one feature or coupling? |
| Domain knowledge | Business meaning | Do changes share the same business reason? |

Example: a file has high frequency, high churn, and many bugs. Static analysis shows the class has many unrelated methods; Git diffs show method groups changing for different features. Together, they build a much stronger Large Class case than commit count alone.

## 24. Using Git History to Prioritize Long Method and Large Class Checks

One way to prioritize reading targets:

1. Take the top files by frequency.
2. Take the top files by churn.
3. Intersect the sets to locate areas that are both frequent and high-volume.
4. Check which methods/classes are touched in diffs.
5. Group edits by business reason.
6. Check cohesion, complexity, and tests.
7. Pick a small area for a trial refactoring if the hypothesis holds.

### Example

Suppose `EnrollmentManager.ts` has:

- 26 commits in 90 days.
- 1,100 lines added/deleted.
- 5 issue categories: payment, certificate, refund, reporting, learner profile.
- 4 large methods appearing repeatedly in diffs.
- Numerous tests having to mock repository, gateway, and notification together.

These signals suggest the class may hold too many responsibilities. Next, group methods by data, invariants, and reasons to change; do not split merely because the file is large.

## 25. Using Git History to Find Duplicate Code

You can find files with similar diffs across commits sharing the same goal:

- A bug fix modifying the same condition in two files.
- A new field added across multiple DTOs/mappers.
- A validation rule changing simultaneously in the API and background jobs.
- Tests changing together because one rule lives in multiple implementations.

Once spotted, compare semantics:

- Do both fragments enforce the same rule?
- Do they share boundaries and lifecycles?
- Do they share security policies?
- Are differences adapter-driven or business-driven?
- If merged, would two consumers be forced to change together in the future?

If logic is identical and shares an owner, Extract Function/Module or a shared policy can cut duplication. If syntax matches while semantics differ, keeping them separate is safer.

## 26. Using Git History to Find Feature Envy

Pick methods that frequently change alongside another model:

- Inspect commits touching both the method and the model.
- Compare which fields/methods the method accesses.
- Check whether the method gets edited whenever the model schema changes.
- Verify whether invariants belong to the model or application workflow.
- Read callers to see who needs that behavior.

If a method in `A` primarily manipulates `B`'s data, Move Method may fit. Yet if the method coordinates multiple aggregates for a use case, keeping it in an application service may be right. Do not move a method solely for high co-change.

## 27. Using Git History to Find Shotgun Surgery

Assemble a list of commits representing one category of business change. For each commit, count:

- Files changed.
- Packages changed.
- Distinct boundaries/owners touched.
- How often the same file cluster recurs across features.
- Similar logic edited in parallel.

A signal worth investigating is **a minor edit to a single rule repeatedly forcing updates across scattered locations**.

Example:

```text
Add WAITING status:
  EnrollmentStatus.ts
  EnrollmentService.ts
  EnrollmentController.ts
  NotificationHandler.ts
  CertificateService.ts
  EnrollmentReport.ts

Update same eligibility condition in:
  EnrollmentService.ts
  CourseController.ts
  EnrollmentJob.ts
```

Check whether each location holds a distinct responsibility or duplicates one rule. If the rule has a clear owner, consider placing the policy at that owner and exposing a clean contract. If locations only forward data or act as adapters, forcing them into one class is unnecessary.

## 28. Never Use Git Blame to Assign Personal Fault

`git blame` identifies the last commit modifying each line; it does not show:

- Who proposed the architectural decision.
- Who reviewed and approved it.
- Who understood the full context.
- Whether the change was driven by urgent requirements or personal choice.
- Whether code came from bots, generators, or cherry-picks.
- Whether a bug stemmed from the current line or an external contract.

Use history to understand evolution and locate context, never to rank developers. Metrics like commit counts, churn, or line counts are not measures of personal productivity.

## 29. Common Mistakes Reading Change Frequency

### 29.1. Treating Frequently Edited Files as Bad Files

A core domain file can change often simply because that is its primary responsibility. Inspect the number of reasons to change, not edit count alone.

### 29.2. Treating High Churn as Poor Code

Major refactorings, renames, formatting, or generated code can produce huge churn. Read diffs and classify first.

### 29.3. Treating Co-Change as Direct Dependency

Two files changing together for a feature does not mean they import each other. Inspect dependency graphs and callers.

### 29.4. Comparing Non-Equivalent Branches or Windows

`main` may squash-merge while another branch keeps granular commits. Comparisons must share identical history rules.

### 29.5. Ignoring Oversized Commits

A repo-wide formatting commit makes every file co-change with every other. Classify mass changes so they do not dominate matrices.

### 29.6. Using Percentages With Tiny Samples

2/2 is 100%, yet reflects only two observations. Report numerator, denominator, and time window.

### 29.7. Ignoring Renames

Renamed files can appear as brand-new files, splitting historical frequency in two. Use `--follow` per file and verify renames.

### 29.8. Treating Metrics as Automated Conclusions

No Git formula automatically proves Long Method, Large Class, or Shotgun Surgery. Metrics only narrow down what to review.

## 30. End-to-End Hotspot Investigation Workflow

1. **Frame the question:** are you looking for frequently edited files, high churn, or co-changing file clusters?
2. **Lock down scope:** repository, branch, time window, packages, and merge rules.
3. **Collect data:** commit counts, numstat, file lists, renames, and metadata.
4. **Filter or tag noise:** generated, vendor, formatting, migrations, releases.
5. **Compute signals separately:** frequency, churn, recency, co-change.
6. **Sample representative commits:** recent commits, high-churn commits, same-feature commits, bug-fix commits.
7. **Read diffs and issues:** determine change intent.
8. **Read current code:** cohesion, ownership, dependencies, complexity, and tests.
9. **Form a smell hypothesis:** state concrete symptoms plus supporting and counter-evidence.
10. **Choose action:** add tests, refine contracts, Extract Method/Class, Move Method, split policy, or keep as-is.
11. **Re-measure after change:** use the same window and rules for comparison.
12. **Document limitations:** squashed history, missing issue metadata, branch rewrites, or small samples.

### Investigation Note Template

```text
Repository / branch:
  [...]

Window:
  [...]

Scope:
  [...]

Commit rules:
  [include/exclude merges, renames, generated, formatting]

Hotspot:
  File/package:
  Commit frequency:
  Churn:
  Last changed:
  Contributors (for historical context only):

Co-change:
  File pair:
  Co-change count:
  Changes A:
  Changes B:
  P(B|A):
  P(A|B):
  Jaccard:
  Sample size:

Representative commits:
  [...]

Smell hypothesis:
  [...]

Supporting evidence:
  [...]

Counter-evidence:
  [...]

Verification:
  [code, tests, issues, reviews, domain]

Decision:
  [refactor / add tests / monitor / keep]

Limitations:
  [...]
```

## 31. Practice Exercise: Investigating EnrollmentManager

Over the past 90 days, a team collected this mock data:

| File | Commit Frequency | Added | Deleted | Co-Change With EnrollmentManager |
| --- | ---: | ---: | ---: | ---: |
| `EnrollmentManager.ts` | 24 | 510 | 390 | — |
| `EnrollmentPolicy.ts` | 14 | 180 | 90 | 10 |
| `CertificateService.ts` | 9 | 140 | 80 | 7 |
| `NotificationHandler.ts` | 8 | 100 | 70 | 5 |
| `GeneratedApi.ts` | 2 | 2,400 | 2,100 | 2 |

Commits were categorized as:

- 6 commits adding or updating eligibility rules.
- 4 commits modifying the certificate workflow.
- 3 commits fixing notifications.
- 5 commits fixing bugs in `EnrollmentManager`.
- 2 formatting/migration commits.
- 4 other feature commits.

Some eligibility commits modified `EnrollmentManager`, `EnrollmentPolicy`, and `CertificateService` together. Some certificate commits touched only `EnrollmentManager` and `CertificateService`.

### Questions

1. Which file has the highest frequency? Which has the highest churn?
2. Why might `GeneratedApi` have huge churn without necessarily being a code smell?
3. If `EnrollmentPolicy` has 14 commits, 10 of which co-occur with `EnrollmentManager`, compute `P(Policy|Manager)`.
4. If `EnrollmentManager` has 24 commits and `EnrollmentPolicy` has 14 commits with 10 co-changes, compute Jaccard similarity.
5. Does co-change between `EnrollmentManager` and `CertificateService` prove Feature Envy? What else must be read?
6. Are the eligibility commits touching three files definitely Shotgun Surgery? State two alternative explanations.
7. Do disparate issue groups all editing `EnrollmentManager` strengthen a Large Class hypothesis?
8. Which diffs should you inspect to check for Duplicate Code between `EnrollmentManager` and `EnrollmentPolicy`?
9. If adding an eligibility condition always requires editing controller, job, and certificate service, how would you investigate ownership and policy?
10. Propose a small refactoring protected by tests and list which metrics you would compare afterward.
11. If history is squashed into one commit per release, what limitation affects co-change?
12. Write a review conclusion containing both supporting evidence and counter-evidence for a smell hypothesis.

### Reference Hints

- `EnrollmentManager` has the highest frequency in the table; `GeneratedApi` has the highest churn.
- `GeneratedApi` may be regenerated from a schema and must be classified before treating it as a design hotspot.
- `P(Policy|Manager)=10/24`, roughly 41.7% of commits touching Manager also touch Policy.
- Jaccard is `10/(24+14-10)=10/28`, roughly 35.7%.
- Co-change with `CertificateService` only hints at a change relationship; read methods, field access, call sites, and issues to confirm Feature Envy.
- Eligibility commits could reflect a legitimate policy requiring updates across multiple adapters; or they could indicate a copied rule creating Shotgun Surgery.
- Multiple business groups editing one class strengthens a Large Class hypothesis, though current methods and responsibilities must be grouped to confirm.
- Diffs must compare logic, conditions, and edge cases—not just file names.
- If a policy has a clear owner, evaluate placing the rule inside that policy/service and having controller/job call the same contract.
- A small refactoring could extract the eligibility policy and add contract tests; re-measure co-change, caller count, test coverage, and files modified per requirement.
- Squashing destroys commit granularity: a release commit can bundle unrelated edits, artificially inflating co-change.
- A good conclusion states data limitations and never asserts a smell from metrics alone.

## 32. Remember

**Combining Git history with code change frequency helps locate what to investigate, not automatically conclude what to refactor.**

Keep four signals distinct:

- **Frequency:** how many commits touch the file.
- **Churn:** how many lines were added and deleted.
- **Recency:** how recently changes occurred.
- **Co-change:** which files regularly appear together in changes.

Then place those signals in context: what requirement each commit served, which responsibility the file owns, how cohesive current code is, what behavior tests protect, and whether edits repeat across features.

Before concluding a hotspot is a code smell, ask:

1. **Does high frequency come from one stable responsibility or multiple independent reasons to change?**
2. **Is churn real logic, or just formatting, renames, generated code, or migrations?**
3. **Is co-change genuine coupling or simply implementing the same feature?**
4. **Do diffs and issues confirm a rule is duplicated or scattered across places?**
5. **Do static analysis, call sites, and tests support the hypothesis?**
6. **Does the proposed refactoring lower change cost while preserving boundaries and semantics?**

The objective is to use Git history as verifiable evidence: **pick the right code area, understand why it changes, verify smells in current code, and measure whether refactoring improves how the system changes**.
