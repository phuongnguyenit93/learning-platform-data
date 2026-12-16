# Distinguishing Divergent Change from Shotgun Surgery via Requirement History

## Lesson Goals

Divergent Change and Shotgun Surgery both make modifications expensive, yet they describe two opposite directions of dispersion.

- **Divergent Change:** one module, class, or file frequently changes for many different kinds of requirements. Multiple business drivers converge on one place.
- **Shotgun Surgery:** one requirement type or one business change forces edits across many modules, classes, or files in different places. One driver scatters across many places.

If you look only at line counts, commit counts, or file counts in a pull request, these two smells are easily confused. Requirement history reveals the **unit of change**: which requirement produced a diff, why a region of code had to change, and where similar changes recur.

This lesson, **"Distinguishing Divergent Change from Shotgun Surgery via Requirement History"**, guides reading issues, pull requests, commits, diffs, tests, and dependencies to tell the two patterns apart. We will build a requirement–module matrix, compare changes of the same kind over time, locate concentrated or scattered responsibilities, and choose verifiable refactorings.

The content belongs to module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. The module teaches identifying Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to detect risks in responsibility and maintainability, while building the habit of verifying with context, tests, and metrics before choosing a refactoring technique. Divergent Change is closely related because a single class gets pulled in many different directions of change.

After this lesson, you will be able to:

- Accurately state the definitions and dispersion directions of Divergent Change and Shotgun Surgery.
- Use issue/requirement history to identify which kind of requirement triggered a change.
- Read PRs, commits, and diffs to map affected modules.
- Distinguish a class with multiple reasons to change from a requirement that edits multiple classes.
- Compute and interpret change dispersion, requirement dispersion, and co-change without treating metrics as conclusions.
- Recognize cases where a large pull request occurs simply because of cross-layer changes or migrations.
- Verify hypotheses using ownership, cohesion, dependency graphs, tests, and domain invariants.
- Choose Extract Class, Move Method, Extract Policy, boundary creation, or contract standardization when backed by evidence.
- Know when multiple modules changing together is sound design and should be kept as is.
- Write a review conclusion containing historical examples, counter-evidence, and concrete actions.

## 1. Two Smells, Two Directions of Dispersion

Begin with two questions:

1. **For how many different kinds of reasons does one region of code change?**
2. **How many different regions of code must one kind of change touch?**

These two questions drive two different investigations.

| Aspect | Divergent Change | Shotgun Surgery |
| --- | --- | --- |
| Starting point | One class/module | One requirement type or one change |
| Pattern | Multiple reasons to change converge on one place | One reason to change spreads across many places |
| Question | Why does this class change for so many unrelated tasks? | Why must this change edit so many classes? |
| Design risk | Multiple responsibilities lumped into one unit | One responsibility or rule scattered across places |
| Historical signal | Same file appears across many unrelated issue groups | Same issue group modifies many files/modules |
| Direction to explore | Split responsibilities, classes, or capabilities | Centralize ownership, policy, or contract |

### Visual Example

~~~text
DIVERGENT CHANGE
Requirement A: change scholarship policy ─┐
Requirement B: change payment rules       ─┼──► EnrollmentManager
Requirement C: change certificate reports ─┘

SHOTGUN SURGERY
Requirement: add WAITING status
       ├──► EnrollmentService
       ├──► EnrollmentController
       ├──► PaymentAdapter
       ├──► NotificationHandler
       ├──► CertificateService
       └──► EnrollmentReport
~~~

In the first diagram, multiple independent causes force one class to change. In the second, one cause forces many classes to be edited.

Both smells can co-exist in the same system. A large class can change for multiple reasons (Divergent Change), while a rule inside that class is simultaneously copied across multiple modules so a single requirement edits many places (Shotgun Surgery).

## 2. Choose the Right Unit of Analysis

Do not assume the unit of analysis is always a file. Depending on the question, you may use:

- A class or module.
- A package or capability.
- A behavior/policy.
- A requirement/issue.
- A PR or group of commits sharing one purpose.
- A recurring change type across multiple releases.

For instance, a PR adding a new status might touch 12 files. If those files are DTOs, serializers, UI mappings, contract tests, and consumer adapters updating against a public contract, file count alone does not prove Shotgun Surgery.

Conversely, a class with 15 methods all serving a single cohesive capability does not necessarily have Divergent Change.

**The unit of analysis must match the question.** When investigating Divergent Change, start from a class/module and group its reasons to change. When investigating Shotgun Surgery, start from one requirement type and group touched files across repeated instances of that change.

## 3. Running Example: An Enrollment System

Suppose a product has these capabilities:

- Enrollment: creating and managing enrollments.
- Payment: collecting fees, refunds, and reconciliation.
- Certificate: issuing certificates.
- Notification: sending emails and alerts.
- Reporting: generating reports.
- Tenant: configuring tenant-specific policies.

A class originally named `EnrollmentManager` gradually gains methods for eligibility, payment, certificates, notifications, and reporting.

Over a 3-month history, we see:

| Issue | Requirement | Changed Files/Modules |
| --- | --- | --- |
| ENR-101 | Change eligibility condition | `EnrollmentManager`, `EnrollmentPolicy` |
| PAY-204 | Add payment method | `EnrollmentManager`, `PaymentAdapter` |
| CERT-088 | Change certificate issuance criteria | `EnrollmentManager`, `CertificateService` |
| RPT-031 | Add report field | `EnrollmentManager`, `EnrollmentReport` |
| ENR-117 | Add tenant override | `EnrollmentManager`, `TenantPolicy` |
| NOTI-052 | Change notification content | `EnrollmentManager`, `NotificationHandler` |

Looking from `EnrollmentManager`, this class changes for many requirement types: eligibility, payment, certificates, reporting, tenants, and notifications. That is a Divergent Change hypothesis.

Looking per issue, some requirements edit only two files, whereas a status change might edit many modules. If the same type of requirement repeatedly forces multiple modules to edit the same rule, that points toward Shotgun Surgery.

You cannot conclude from the table alone. Read diffs to tell whether `EnrollmentManager` merely orchestrates or actually contains logic belonging to those other capabilities.

## 4. Use Requirement History Instead of Just Counting Commits

A commit message might say "update enrollment" without revealing the actual intent. Issues, tickets, or requirements usually classify the change much more accurately.

For each change, collect:

- Requirement/issue ID.
- Requirement type: feature, bug fix, policy change, migration, refactor, dependency upgrade.
- Affected capability or domain concept.
- Related PRs/commits.
- Files/modules with actual logic changes.
- Reason each file had to change.
- Tests added or updated.
- Owner of the behavior before and after the change.

A useful history table:

| Change ID | Requirement Type | Capability | Primary File | Reason for Change |
| --- | --- | --- | --- | --- |
| ENR-101 | Policy change | Eligibility | `EnrollmentPolicy` | Prerequisite rule |
| PAY-204 | Feature | Payment | `PaymentAdapter` | Provider integration |
| CERT-088 | Policy change | Certificate | `CertificatePolicy` | Issuance criteria |
| RPT-031 | Feature | Reporting | `EnrollmentReport` | Report projection |

Do not lump all commits in a PR under one requirement if the PR combines independent goals. When tickets are bundled or commit messages lack context, mark confidence low and look up PR descriptions or design decisions available within scope.

## 5. Investigation Process for Divergent Change

Start from a suspect class/module:

1. Choose an appropriate time window.
2. List issues/PRs modifying that region of code.
3. Group changes by requirement type or capability.
4. Read diffs to identify which methods/fields changed.
5. Check whether each change group shares invariants and an owner.
6. Check whether the class has distinct method groups serving unrelated reasons.
7. Inspect test setups and dependencies for each method group.
8. Evaluate a responsibility-splitting hypothesis.

### Example

`EnrollmentManager` appears across these issue groups:

| Requirement Group | Issue Count | Methods Edited in Class |
| --- | ---: | --- |
| Eligibility | 7 | `evaluateEligibility`, `confirm` |
| Payment | 5 | `capturePayment`, `refund` |
| Certificate | 4 | `issueCertificate` |
| Reporting | 3 | `buildReportRow` |
| Notification | 4 | `notifyLearner` |

Issue count is only a signal. Check whether the class actually implements multiple independent behaviors or whether its methods are merely coordinating adapters.

If `evaluateEligibility` and `capturePayment` use different data, invariants, and collaborators, the class is likely bundling multiple responsibilities. If all methods simply invoke one application use case under a unified workflow, the class may be a reasonable coordinator.

## 6. Investigation Process for Shotgun Surgery

Start from one type of requirement:

1. Pick a specific business change, such as adding an enrollment status.
2. Find similar issues that occurred earlier.
3. For each instance, list modified modules/files.
4. Read diffs to separate business logic, adapters, tests, and generated output.
5. Identify which rules were duplicated or which mappings required manual updates.
6. Check whether modules depend on a stable contract.
7. Identify a sensible single owner for the behavior.
8. Evaluate whether centralizing the rule reduces repeated edits without breaking boundaries.

### Example

Three additions of a status:

| Requirement | Modified Modules |
| --- | --- |
| Add `WAITING` | Enrollment, Payment, Notification, Certificate, Report |
| Add `SUSPENDED` | Enrollment, Payment, Notification, Certificate, Report |
| Add `EXPIRED` | Enrollment, Payment, Notification, Certificate, Report |

If each module maintains its own `switch` and independently interprets the same state transitions, history strengthens the Shotgun Surgery or Duplicate Code hypothesis.

If each module merely reacts differently to an event contract, editing consumers can be intentional design. Read the code and contracts before consolidating logic.

## 7. The Requirement–Module Matrix

A simple tool is a matrix with requirements as rows and modules as columns. Mark a cell when a requirement alters behavior inside that module.

Example:

| Requirement | Enrollment | Payment | Certificate | Notification | Reporting |
| --- | ---: | ---: | ---: | ---: | ---: |
| Eligibility policy | 1 | 0 | 0 | 0 | 0 |
| Payment provider | 1 | 1 | 0 | 0 | 0 |
| Certificate rule | 1 | 0 | 1 | 0 | 0 |
| Report field | 1 | 0 | 0 | 0 | 1 |
| Notification template | 1 | 0 | 0 | 1 | 0 |
| Add enrollment status | 1 | 1 | 1 | 1 | 1 |

The matrix gives two views:

- **By column:** how many distinct requirement types impact a single module? This starts a Divergent Change investigation.
- **By row:** how many modules does a single requirement impact? This starts a Shotgun Surgery investigation.

### Do Not Weight Every Cell Equally

A test file changing because an assertion updated is not equivalent to a policy module changing. Classify the kind of change:

- Business logic.
- Adapter/serialization.
- UI/view mapping.
- Tests.
- Schema/migration.
- Generated code.
- Documentation.
- Formatting.

You can build separate matrices for business logic versus all files to avoid conclusions distorted by raw file counts.

## 8. Reading Both Dispersion Directions with Metrics

The following metrics help screen history, though no universal threshold automatically confirms a smell.

### 8.1. Requirement Dispersion of a Module

Count how many distinct requirement groups caused a module to change within a window:

\[
RequirementDispersion(M) = \left|\{R : R \text{ modifies } M\}\right|
\]

For instance, `EnrollmentManager` was modified by 6 distinct requirement groups. That is a signal to inspect whether those groups belong to the same capability.

If requirement groups are classified too broadly, the metric looks artificially low. If every small ticket is treated as its own type, it looks artificially high. Group by business reason, not merely by ticket ID.

### 8.2. Module Dispersion of a Requirement

Count how many distinct logic modules are modified by one type of requirement:

\[
ModuleDispersion(R) = \left|\{M : R \text{ modifies } M\}\right|
\]

If a status change routinely touches 7 modules, inspect what each module does and whether rules are duplicated.

### 8.3. Co-Change

Co-change measures how often two files/modules change together in the same commit or purposeful change set. It helps spot file clusters that move together, yet does not prove direct runtime dependencies.

You can use:

\[
P(B|A) = \frac{CoChange(A,B)}{Changes(A)}
\]

and Jaccard:

\[
J(A,B)=\frac{CoChange(A,B)}{Changes(A)+Changes(B)-CoChange(A,B)}
\]

Always report sample counts and time windows. A 100% rate over two commits is too weak to establish coupling.

### 8.4. Ratio of Logic Files to Total Changed Files

You can classify changed files into business logic, adapters, tests, generated code, and docs. The ratio of logic files reduces noise when one requirement updates many snapshots or schemas.

Do not treat this metric as a quality standard. Classification criteria must be documented and applied consistently.

## 9. A Large Pull Request Is Not Necessarily Shotgun Surgery

A PR changing 25 files can be a legitimate cross-layer change:

- API request/response schema.
- Domain model.
- Persistence mapping.
- Event contract.
- UI mapping.
- Tests.
- Documentation.

If each file fulfills a distinct role, behavior is clearly owned, and logic is not duplicated, that can be normal development.

Conversely, a PR editing only 4 files can be Shotgun Surgery if the exact same rule is duplicated in 4 modules and each copy must be edited whenever the rule changes.

Distinguish carefully:

| Signal | Potentially Legitimate | Potential Shotgun Surgery |
| --- | --- | --- |
| Many files in one PR | Contract changed and each adapter updated | Same policy duplicated in multiple places |
| Many modules changing together | Each module reacts per its own responsibility | No owner; each module re-interprets the rule |
| Tests across packages changing | Tests protect each boundary's behavior | Tests repeat the same rule due to copied implementations |
| New enum touches many switches | Consumers have distinct state-specific behavior | All switches duplicate the same state transitions |
| Many mapping files changing | Schema contract changed | Mapping logic lacks a single source of truth |

## 10. A Frequently Changing Class Is Not Necessarily Divergent Change

A class can change often simply because it owns an actively evolving capability. For example, `EnrollmentPolicy` might change frequently when all changes concern eligibility rules.

This reflects sound cohesion when:

- Changes share one business reason.
- Methods and fields protect the same invariants.
- Collaborators have clear relationships.
- Tests verify the class as a meaningful unit.
- Callers rely on one consistent contract.
- Ownership is not split across unrelated capabilities.

Divergent Change is more suspect when:

- Unrelated requirement categories edit the same class.
- Method groups use disjoint fields and dependencies.
- A reporting change breaks payment code or vice versa.
- Multiple teams with separate roadmaps regularly edit the same class.
- The class has multiple independent reasons to change.

## 11. Distinguishing Divergent Change from Shotgun Surgery in the Same History

Use a comparison table:

| Question | If "Yes" | Hypothesis to Examine |
| --- | --- | --- |
| Is the same class edited for multiple unrelated capabilities? | Multiple causes converge on one class | Divergent Change |
| Does one policy change edit multiple classes containing similar logic? | One cause spreads across places | Shotgun Surgery |
| Does a class coordinate modules without holding policies? | Possibly a coordinator | Insufficient evidence |
| Do multiple modules change for a new public contract? | Possibly consumer adaptation | Insufficient evidence |
| Does one module have many issues sharing the same invariant? | Possibly strong cohesion | Insufficient evidence |
| Do many files change together across different features? | Possible coupling or co-change | Read issues and diffs |

### Quick Diagnostic Questions

- For Divergent Change: "If we split this class by capability, can each requirement group evolve independently?"
- For Shotgun Surgery: "If this rule changes again, can we edit one owner while consumers rely on a stable contract?"

The two questions lead to different refactoring strategies.

## 12. Combined with Large Class and Long Method

Divergent Change often accompanies Large Class or Long Method.

For instance, a class is edited for eligibility, payment, reporting, and certificates. A long method inside it may contain steps for several capabilities.

Verify:

- Group methods by requirement history.
- Compare fields/collaborators used by each group.
- Read long methods and segment them by behavior.
- Check for multiple independent reasons to change inside the same method.
- Check whether tests must instantiate the whole class just to test one policy.
- Extract parts with distinct invariants and owners.

If a class is small yet one method has many steps in a single workflow, it may be Long Method without Divergent Change. If a class is large yet all methods serve one cohesive aggregate, do not split solely because of LOC.

## 13. Combined with Duplicate Code

Shotgun Surgery often accompanies Duplicate Code when the same rule is copied across multiple modules.

For example, eligibility rules are re-implemented inside:

- Enrollment API.
- Admin job.
- Payment event consumer.
- Certificate handler.

Each time a condition is added, all four implementations must be updated.

Verify:

1. Compare conditions and evaluation order.
2. Compare test cases and expected results.
3. Confirm shared domain concept and invariants.
4. Check bug-fix history to see whether fixes touched copies in parallel.
5. Identify a single owner able to provide the policy or contract.
6. Check whether consumers need the decision result or the entire implementation.

If semantics match, consider Extract Policy/Function or a shared module. If consumers have distinct boundary-specific policies, do not force one abstraction.

## 14. Combined with Feature Envy

A class can change for multiple capabilities (Divergent Change) while a method inside operates mostly on another class's data (Feature Envy).

For instance, `EnrollmentManager` has a method creating certificates that reads many fields of `CertificatePolicy` and `Course`. History shows certificate issues always edit that method in `EnrollmentManager` alongside fields in `CertificatePolicy`.

Investigate:

- Does the method belong to use-case orchestration or certificate policy?
- Which data owns the invariants?
- Can Move Method apply without creating reverse dependencies?
- Does `EnrollmentManager` still need to know `CertificatePolicy` internals?
- Do callers need the behavior or just the outcome?

Move Method fits only when the destination genuinely owns the behavior. Never move workflows into entities solely to shrink a manager's line count.

## 15. Combined with Change Coupling and Ownership

Change coupling is the relationship between components that frequently change together. It can flag a boundary worth reviewing.

Distinguish carefully:

- **Change coupling:** two modules change together in history.
- **Runtime coupling:** one module calls or depends on another at runtime.
- **Semantic coupling:** two modules must understand the same rule or invariant.
- **Organizational coupling:** multiple teams must coordinate to finish one change.

Shotgun Surgery is most concerning when change coupling and semantic coupling coincide: the same rule is implemented in multiple places. Change coupling alone may simply reflect consumers reacting to a contract.

Divergent Change is most concerning when one module accumulates independent reasons to change and conflicting ownerships.

### Ownership Map

| Capability | Business Owner | Primary Behavior Module | Consumers |
| --- | --- | --- | --- |
| Eligibility | Enrollment domain | `EligibilityPolicy` | API, admin job |
| Payment capture | Payment domain | `PaymentService` | Enrollment use case |
| Certificate issuance | Certificate domain | `CertificateService` | Event consumer |
| Notification | Communication domain | `NotificationHandler` | Event consumer |
| Reporting | Reporting domain | `EnrollmentProjection` | Report API |

This table illustrates how to frame questions. Actual ownership must be confirmed with domain teams and the current architecture.

## 16. Reading PRs and Commits to Find Causes of Change

A workflow for reading history:

1. Gather issue IDs and requirement descriptions.
2. Locate corresponding PRs/commits.
3. Read goals and acceptance criteria.
4. List changed files/modules.
5. Classify files by role.
6. Read diffs of logic files, not just tests or generated output.
7. Inspect which behaviors new tests verify.
8. Record why each module had to change.
9. Compare against similar prior issues.
10. Verify who owns policies and contracts.

Git commands to explore history:

~~~bash
git log --oneline --all --grep="ENR-"
git log --since="90 days ago" --name-status -- path/to/module
git show --stat --find-renames <commit>
git show <commit> -- path/to/EnrollmentManager.ts
git log --follow --oneline -- path/to/EnrollmentManager.ts
~~~

`grep` searches commit messages only. If issue IDs are omitted from commits, inspect PRs or the issue tracker with available tools. Do not infer intent from vague commit titles.

## 17. Using Diffs to Distinguish Logic from Adapters

When a requirement touches multiple modules, classify what changed in each file:

| Diff Type | Example | Interpretation |
| --- | --- | --- |
| Domain policy | Eligibility condition | Potentially scattered behavior |
| State transition | Pending → Confirmed | Identify lifecycle owner |
| Adapter mapping | Domain state to HTTP status | Likely adapter's own responsibility |
| Serialization | Adding a JSON field | Contract adaptation |
| Persistence mapping | Adding DB column or enum | Schema boundary |
| UI mapping | Displaying status labels | Presentation concern |
| Tests | Adding corresponding cases | Evidence protecting behavior |
| Generated code | Client/schema outputs | Do not count as duplicated logic |

Five modules each containing a `switch` with business rules is far more suspect than five modules merely mapping the same state for their own presentation or protocol.

## 18. Checking Reasons to Change via a Change Matrix

One way to organize data is a class/module × requirement-type matrix:

| Module | Eligibility | Payment | Certificate | Reporting | Notification |
| --- | ---: | ---: | ---: | ---: | ---: |
| `EnrollmentManager` | 1 | 1 | 1 | 1 | 1 |
| `EligibilityPolicy` | 1 | 0 | 0 | 0 | 0 |
| `PaymentService` | 0 | 1 | 0 | 0 | 0 |
| `CertificateService` | 0 | 0 | 1 | 0 | 0 |
| `ReportProjection` | 0 | 0 | 0 | 1 | 0 |
| `NotificationHandler` | 0 | 0 | 0 | 0 | 1 |

`EnrollmentManager` is edited for many unrelated requirement types, making it a Divergent Change candidate. Dedicated modules display focused patterns.

Another matrix tracking one requirement type over time:

| Requirement | `EnrollmentManager` | `EnrollmentPolicy` | `AdminJob` | API Controller | Report |
| --- | ---: | ---: | ---: | ---: | ---: |
| Eligibility rule change #1 | 1 | 1 | 1 | 1 | 0 |
| Eligibility rule change #2 | 1 | 1 | 1 | 1 | 0 |
| Eligibility rule change #3 | 1 | 1 | 1 | 1 | 0 |

If diffs show the same rule edited in multiple places, Shotgun Surgery warrants investigation. If files merely adapt to a new contract, evidence is not yet sufficient.

## 19. Avoiding Traps in Requirement History

### Overly Broad Tickets

A ticket named "Enrollment improvements" might bundle eligibility, payment, and reporting. Treating it as a single requirement undercounts Divergent Change.

Solution: group by behavior/acceptance criteria or independent parts inside PRs.

### Overly Granular Tickets

One requirement might be split into multiple technical tickets, making a single logic change appear like multiple independent reasons.

Solution: group tickets by capability and business goal.

### Multi-Purpose PRs

One PR may mix bug fixes, refactors, and features. Do not use PR file counts as a Shotgun Surgery metric without classifying diffs.

### Mass Migrations or Renames

Migrations can touch hundreds of files. Without filtering migrations out from logic changes, co-change and dispersion become inflated.

### Generated Code and Snapshots

Generated clients, snapshots, and lockfiles create many modified files without representing rule ownership.

### Missing Metadata

If issue IDs are absent from commits, commits are squashed, or PR history is inaccessible, confidence drops. Document data limitations instead of guessing.

## 20. When Multiple Modules Changing Together Is Sound Design

Not every shotgun-like diff is Shotgun Surgery.

For instance, adding a required field to a public API may require updating:

- Domain model storing the field.
- Repository mapping.
- API DTO.
- Serializer.
- Consumer client.
- Validation.
- Contract tests.
- Documentation.

That is a cross-boundary contract update. Each module owns a distinct responsibility.

A status change may require multiple consumers to react under their own policies. If each consumer simply translates an event into its own action, centralizing all behavior into one module is unnecessary.

Keep the design when:

- Each module has one clear reason to change.
- No policies are duplicated.
- Inter-module contracts are stable and tested.
- Data ownership is clear.
- Changes in one consumer do not break another consumer's invariants.
- Centralizing logic would invert dependencies or introduce harmful coupling.

## 21. Choosing Refactorings for Divergent Change

When a class changes for multiple independent reasons, identify groups of behavior and data that can separate.

Suitable techniques include:

- **Extract Class:** separate a cohesive group of behaviors and state.
- **Move Method:** move a method to the class owning the data or invariants.
- **Extract Policy:** extract independently changing business rules.
- **Split Phase:** separate processing stages with clear inputs/outputs.
- **Introduce Parameter Object:** group related data when parameter lists reflect a concept.
- **Facade / Application Service:** keep orchestration in one place while policies reside with capability owners.

For example, `EnrollmentManager` currently handles payment, certificates, and reporting. Move those capabilities to their respective services and keep the manager/application service focused on use-case orchestration.

### Do Not Split Mechanically by Method Name

Before running Extract Class, verify:

- Do the methods share data and invariants?
- Do they change for the same reason?
- Are there independent callers?
- Does the new class have a clear owner?
- Does splitting create circular dependencies or longer call chains?
- Can tests protect the new contract?

## 22. Choosing Refactorings for Shotgun Surgery

When one requirement type forces edits across many places, look for duplicated behavior or unclear ownership.

Suitable techniques include:

- **Extract Function/Policy:** consolidate semantically identical rules under one owner.
- **Move Method:** move behavior to the invariant owner.
- **Introduce Shared Contract:** standardize schemas or interfaces between producers and consumers.
- **Encapsulate Collection/State:** control where state transitions happen.
- **Replace Conditional with Polymorphism/State:** when multiple switches duplicate the same state behavior and the domain model fits.
- **Event / Domain Event:** decouple producers from consumers when eventual consistency is acceptable.
- **Module Boundary:** expose clean APIs so consumers use behavior without knowing implementation details.

### Events Do Not Automatically Cure Shotgun Surgery

Switching to events reduces synchronous dependencies, yet consumers still must understand contracts and react per business rules. If the same rule is copied into every consumer, events merely move the scattered logic.

Verify:

- Does the event state a fact that occurred, or issue a command to consumers?
- Who owns state transitions?
- Do consumers share the same policy or perform distinct actions?
- How are versioning and backward compatibility handled?
- How are duplicate deliveries and idempotency handled?
- Is eventual consistency acceptable?

## 23. Avoid Refactorings That Introduce New Smells

A fix can reduce one smell while creating another:

- Splitting `EnrollmentManager` into 12 tiny services that call one another in circles: Inappropriate Intimacy or Middle Man.
- Dumping every rule into `SharedPolicy`: a new Large Class or God Object.
- Creating a shared utility taking many flags: Long Method and conditional complexity.
- Routing every status through one central event consumer: the central coordinator becomes a hotspot.
- Moving a method into an entity while forcing the entity to call repositories: inverted dependency direction.
- Creating one abstraction for two rules that only match syntactically: coupling across distinct policies.

After refactoring, rebuild the requirement–module matrix to verify dispersion actually dropped where intended while keeping tests and boundaries clear.

## 24. Complete Analysis Example

A team records 12 changes over 6 months:

| ID | Requirement Type | `EnrollmentManager` | `PaymentService` | `CertificateService` | `ReportService` |
| --- | --- | ---: | ---: | ---: | ---: |
| R1 | Eligibility | 1 | 0 | 0 | 0 |
| R2 | Payment provider | 1 | 1 | 0 | 0 |
| R3 | Certificate rule | 1 | 0 | 1 | 0 |
| R4 | Report field | 1 | 0 | 0 | 1 |
| R5 | Eligibility | 1 | 0 | 0 | 0 |
| R6 | Refund policy | 1 | 1 | 0 | 0 |
| R7 | Certificate rule | 1 | 0 | 1 | 0 |
| R8 | Payment retry | 1 | 1 | 0 | 0 |
| R9 | Report export | 1 | 0 | 0 | 1 |
| R10 | Add `WAITING` status | 1 | 1 | 1 | 1 |
| R11 | Eligibility | 1 | 0 | 0 | 0 |
| R12 | Notification/report | 1 | 0 | 0 | 1 |

Initial observations:

- `EnrollmentManager` appears in 12/12 requirements.
- `PaymentService` appears in 4/12.
- `CertificateService` appears in 3/12.
- `ReportService` appears in 4/12.
- R10 touches all four modules.

### Analyzing Divergent Change

`EnrollmentManager` is edited for eligibility, payment, certificates, reporting, and notifications. This is a strong signal to investigate multiple reasons to change converging on one class.

Read diffs to check whether the manager contains logic or merely orchestrates. If method groups have separate invariants and dependencies, Extract Class / Move Method may fit.

### Analyzing Shotgun Surgery

R10 adds `WAITING` and touches four modules. A single issue is not enough to conclude. Look up prior status additions or similar eligibility edits.

If each module simply maintains its own adapter mapping and event consumer, that can be reasonable. If the exact same eligibility condition is copied across all four modules and edited each time, Shotgun Surgery / Duplicate Code is suspect.

### Next Evidence Needed Before Deciding

- Read R10's issue and acceptance criteria.
- Read logic diffs in each module.
- Check prior changes of the same kind.
- Verify policy owners and contracts.
- Check whether tests verify one rule source or multiple copies.
- Propose a small refactor, then re-measure the change matrix afterward.

## 25. Decision Tree: Choosing the Investigation Direction

~~~mermaid
flowchart TD
    A["Select a code region or requirement"] --> B{"Start from class/module?"}
    B -- "Yes" --> C["Group history by requirement reason"]
    C --> D{"Multiple independent reasons edit one class?"}
    D -- "Yes" --> E["Investigate Divergent Change"]
    D -- "No" --> F["Inspect cohesion and responsibilities"]
    B -- "No, start from requirement" --> G["Group files/modules across similar changes"]
    G --> H{"One rule edited repeatedly in many places?"}
    H -- "Yes" --> I["Investigate Shotgun Surgery and Duplicate Code"]
    H -- "No" --> J["Inspect adapters, contracts, and boundaries"]
    E --> K["Read diffs, callers, tests, ownership"]
    I --> K
    F --> K
    J --> K
    K --> L{"Is evidence strong enough?"}
    L -- "No" --> M["Record limitations and monitor"]
    L -- "Yes" --> N["Choose small refactor and protective tests"]
~~~

## 26. Requirement-History Review Checklist

~~~text
Scope:
  Repository / branch:
  Time window:
  Capability:

Historical Data:
  Requirement/issue:
  PR/commit:
  Change type:
  Logic files/modules:
  Test/adapter/generated files:

Divergent Change:
  Class/module inspected:
  Requirement groups:
  Affected methods/fields:
  Independent reasons to change:
  Supporting evidence:
  Counter-evidence:

Shotgun Surgery:
  Requirement type inspected:
  Similar prior changes:
  Modified modules/files:
  Duplicated rules/mappings:
  Current owner:
  Supporting evidence:
  Counter-evidence:

Verification:
  Diffs:
  Callers/dependencies:
  Tests/contracts:
  Domain owner:
  Data limitations:

Decision:
  [keep / monitor / refactor]
Technique:
  [...]
Protective tests:
  [...]
Metrics to revisit:
  [...]
Next review trigger:
  [...]
~~~

## 27. Practice Exercise: Adding the `WAITING` Status

Across three releases, whenever adding or modifying an enrollment status, the team records changed files:

| Requirement | Purpose | Changed Files |
| --- | --- | --- |
| ENR-10 | Add `PENDING` status | `EnrollmentManager`, `EnrollmentStatus`, `AdminController` |
| ENR-24 | Add `CONFIRMED` status | `EnrollmentManager`, `EnrollmentStatus`, `PaymentAdapter`, `ReportMapper` |
| ENR-39 | Add `WAITING` status | `EnrollmentManager`, `EnrollmentStatus`, `PaymentAdapter`, `CertificateService`, `NotificationHandler`, `ReportMapper` |
| ENR-45 | Change eligibility rule | `EnrollmentManager`, `EligibilityPolicy`, `AdminController` |
| PAY-18 | Add payment provider | `EnrollmentManager`, `PaymentAdapter` |
| CERT-21 | Change certificate criteria | `EnrollmentManager`, `CertificateService` |

Reading diffs further reveals:

- `EnrollmentManager` contains `switch` statements for status, eligibility, payment, and certificates.
- `PaymentAdapter` has its own mapping to provider statuses.
- `CertificateService` has a policy checking eligible statuses for issuance.
- `ReportMapper` simply maps statuses to report labels.
- `AdminController` calls `EnrollmentManager` and renders error codes.
- Several identical eligibility conditions are copied between `EnrollmentManager` and `AdminController`.

### Questions

1. Does `EnrollmentManager` show signs of Divergent Change? Which requirement groups support the hypothesis?
2. Is ENR-39 enough to prove Shotgun Surgery? Why or why not?
3. How do the files touched in ENR-39 serve different roles?
4. Which smell applies to eligibility rules copied between `EnrollmentManager` and `AdminController`?
5. Should `PaymentAdapter`'s provider status mapping move into `EnrollmentManager`? State your reason.
6. Does `CertificateService` own certificate issuance invariants? What evidence should be checked?
7. If every new status forces editing `switch` statements across 5 consumers, how would you inspect contracts and state ownership?
8. Propose one refactoring for Divergent Change and one for Shotgun Surgery.
9. Which tests are needed before making changes?
10. After refactoring, how should the requirement–module matrix change to prove improvement?
11. Give at least two pieces of counter-evidence against the smell hypotheses.
12. Write a review conclusion with confidence level and revisit conditions.

### Reference Hints

- `EnrollmentManager` appears across unrelated requirement groups: eligibility, payment, certificates, and statuses. That supports Divergent Change, provided we verify whether the manager holds logic rather than merely orchestrating.
- ENR-39 touches six files, yet those files may handle state definitions, provider mappings, certificate policies, notifications, and report presentation. File count alone does not prove Shotgun Surgery.
- Copied eligibility logic in `EnrollmentManager` and `AdminController` is a Duplicate Code candidate; compare semantics and tests before building a shared policy.
- `PaymentAdapter` likely should retain its own mapping because that is the provider boundary.
- `CertificateService` likely owns certificate issuance policies if invariants belong to the certificate capability.
- State transitions need clear ownership; consumers can react via contracts/events without duplicating whole policies.
- Refactoring Divergent Change can separate Payment/Certificate behavior out of `EnrollmentManager`.
- Refactoring Shotgun Surgery can consolidate eligibility rules into one `EligibilityPolicy` so controller/jobs call the same contract.
- Tests must protect state transitions, error mapping, payment provider mapping, certificate eligibility, and report presentation.
- The post-refactor matrix should show eligibility requirements primarily editing the policy owner and necessary adapters, with the manager no longer changing for independent capabilities.
- Counter-evidence: the manager only orchestrates; each module has distinct policies; files only update adapters/contracts; requirement history suffered from bundled tickets.
- Conclusions should record confidence level, data scope, tests, and items needing confirmation from domain owners.

## 28. Common Mistakes

### 28.1. Confusing Many Changed Files with Shotgun Surgery

A cross-layer change can be sound design. Look for duplicated logic or unclear ownership.

### 28.2. Confusing Many Commits with Divergent Change

One class may change frequently for the same capability. Group by business reason, not raw commit count.

### 28.3. Using Ticket IDs as Requirement Categories

One ticket can bundle multiple goals; several tickets can describe the same kind of change. Classify by behavior and acceptance criteria.

### 28.4. Treating All Consumers as Duplication

Consumers may need distinct reactions. Merge behavior only when semantics align.

### 28.5. Moving Everything into One Shared Module

A shared module can become a Large Class, God Object, or central coupling bottleneck. Establish clear ownership and boundaries.

### 28.6. Splitting Classes Only to Lower Reason Counts on Paper

If the resulting classes still call back and forth and change together, the smell remains unresolved.

### 28.7. Neglecting Tests and Compatibility

Changing owners or contracts can alter error mapping, event ordering, state transitions, and consumer behavior.

### 28.8. Concluding from Incomplete History

Squashes, merges, missing ticket metadata, and large migrations distort metrics. Document limitations explicitly.

## 29. Key Takeaways

Divergent Change and Shotgun Surgery both reflect the cost of change, yet require investigating from two opposite directions:

- **Divergent Change:** start from a class/module and ask why multiple unrelated requirement types force that single place to change.
- **Shotgun Surgery:** start from a requirement and ask why one kind of change forces edits across many modules or duplicated rules.

Requirement history helps separate drivers from impacted sites. Requirement–module matrices, diffs, callers, ownership, tests, and co-change provide evidence for verification. Commit counts, file counts, and module counts are merely screening signals.

Before refactoring, ask:

1. **Is a module changing for multiple independent capabilities or one core responsibility?**
2. **Does a requirement touch multiple modules due to cross-layer contracts or scattered rules?**
3. **Do diffs modify the same logic or separate adapter/presentation concerns?**
4. **Who owns the invariants and behavior being changed?**
5. **Can we separate responsibilities or centralize policies without creating harmful new dependencies?**
6. **Which tests prove semantics are preserved and consumers still work?**
7. **After refactoring, does history of similar changes show less dispersion?**

The goal is not making every requirement edit one file or giving every class only one commit type. The goal is ensuring **each capability has a clear home, changes propagate only across boundaries that truly need to react, and requirement history demonstrates meaningful reductions in the cost of change**.
