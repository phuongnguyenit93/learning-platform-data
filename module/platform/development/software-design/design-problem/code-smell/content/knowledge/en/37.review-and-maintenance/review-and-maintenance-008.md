# Re-Evaluating Signals After Requirements or System Structure Change

## Lesson Objectives

Code smells are not permanent labels stamped onto a class or module forever. A design can fit today's requirements yet become hard to maintain after the product expands, data grows, boundaries shift, or a dependency is replaced. Conversely, a code area that once showed smell signals may have improved after refactoring, leaving old checklists out of step with current risk.

The lesson **"Re-Evaluating Signals After Requirements or System Structure Change"** guides how to sustain code smell diagnosis throughout the product lifecycle. Rather than reviewing only when spotting a long method or large class, the team identifies which changes alter responsibilities, dependencies, data flows, and reasons to change—and then revisits smell hypotheses with fresh evidence.

This material belongs to the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to detect responsibility and maintainability risks. Periodic and event-driven reviews help teams spot new smells, check whether old smells persist, and pick refactoring techniques suited to current context.

After this lesson, you can:

- Explain why smells shift with requirements, scale, dependencies, and system structure.
- Recognize triggers requiring re-review of a code area.
- Distinguish business changes, architectural changes, operational changes, and organizational changes.
- Inspect diffs, issues, callers, dependency graphs, tests, and telemetry to verify new signals.
- Re-evaluate Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery after major changes.
- Detect new smells caused by altered abstractions, module boundaries, or data ownership.
- Recognize stale signals and close findings with evidence.
- Prioritize reviews by impact, likelihood, and affected scope.
- Establish a review cadence suited to release rhythm and risk.
- Record decisions, owners, revisit triggers, and evidence so subsequent reviews can continue smoothly.

## 1. Code Smells Change Over Time

A code smell describes a structural pattern that can raise change cost or obscure responsibilities. It is neither an automatic bug nor a permanent verdict.

For instance, a service initially handles only an enrollment flow. As the product adds payments, certificates, refunds, reporting, and notifications, the service can gradually turn into a Large Class. New methods get added per requirement, making some methods long and forcing multiple callers to change together. This can surface Long Method and Shotgun Surgery simultaneously.

A refactor may separate capabilities into distinct modules. After that change:

- The old class is smaller with fewer reasons to change.
- Some duplicated logic moves into a shared policy.
- A method moves to where data is owned.
- Yet the new modules might introduce a dependency cycle or a new façade becomes a hotspot.
- A shared abstraction might grow too broad as new requirements emerge.

Therefore, reviews must answer **"does the current design still fit current requirements and structure?"** rather than merely asking "was the previous finding fixed?"

### Three States of a Finding

| State | Meaning | Action |
| --- | --- | --- |
| Still valid | Current evidence still shows risk | Keep finding, update scope and priority |
| Changed | Smell decreased, transformed, or shifted elsewhere | Inspect new structure, close or open a new finding |
| Insufficient evidence | Signals have not confirmed root cause | Record unknowns and next verification step |

Do not keep a finding open indefinitely just because it used to be true. Nor close a finding just because a class name or line count changed.

## 2. Which Changes Trigger a Review?

Do not wait for a dedicated "code cleanup sprint" to revisit design. Certain changes generate fresh evidence or invalidate old assumptions.

### Business Requirement Changes

- Adding a new status or business rule.
- Adding a user group or tenant.
- Adding a new workflow into an existing service.
- Changing eligibility conditions or policies.
- Adding channels invoking the same use case, such as APIs, jobs, and event consumers.
- Changing fee calculation, access permissions, or data lifecycles.

These changes can lengthen a method, load extra responsibilities onto a class, or force updates to the same rule in multiple places.

### Architectural Changes

- Splitting or merging modules.
- Moving from monolith to service boundaries.
- Changing dependency direction.
- Moving logic from controllers to application services or domain models.
- Replacing repositories, event buses, or adapters.
- Adding caches, queues, or read models.
- Shifting transaction boundaries.

These changes can cause Feature Envy to emerge in new places, alter ownership, or create cross-module coupling.

### Data and Scale Changes

- Record volume surges.
- An aggregate gains many new fields or states.
- Query patterns shift.
- Data becomes multi-tenant or partitioned.
- New data types require serialization/validation.
- Update frequency and concurrency increase.

A method once short enough can turn into a Long Method when many data branches are added. A once-cohesive class can become a Large Class as capabilities multiply.

### Dependency and Platform Changes

- Upgrading framework/runtime versions.
- Replacing SDKs or libraries.
- External APIs changing schemas or error contracts.
- Changing databases or message brokers.
- Removing a legacy dependency.
- Adding a new service or adapter.
- Changing authentication/authorization mechanisms.

A new dependency can force multiple modules to understand a new set of details or create an overly broad wrapper layer.

### Organizational and Operational Changes

- A new group takes ownership of a capability.
- Package ownership transfers between teams.
- One service is modified independently by multiple teams.
- Incidents recur in a code area.
- Review turnaround or lead time increases.
- Releases touch many packages for the same type of request.
- Multiple hotfixes land at the same boundary.

Organizational shifts do not automatically prove smells, yet they often expose unclear responsibility boundaries.

## 3. Distinguishing Triggers from Conclusions

A trigger only tells you to ask questions. It is not yet sufficient evidence to refactor.

For example: adding a `WAITING` status is a trigger to inspect related switches and mappings. It does not prove Duplicate Code or Shotgun Surgery. Each module may handle the status under a distinct responsibility, making coordinated updates appropriate.

Similarly:

- A file growing by 100 lines is a trigger to read the diff, not automatically Large Class.
- Two files changing together is a trigger to inspect co-change, not proof of Feature Envy.
- A 60-line method is a trigger to examine cohesion and branches, not automatically Long Method.
- A class with many collaborators is a trigger to verify boundaries, not automatically bad design.
- A module with many imports is a trigger to check dependency direction, not automatically harmful coupling.

**Good reviews turn signals into verifiable hypotheses before deciding.**

## 4. Building an Impact Map After Changes

When a requirement or structure changes, map potentially affected areas before concluding smells.

An impact map may include:

1. Changed requirement or decision.
2. Related use cases and entry points.
3. Related domain concepts, states, and invariants.
4. Modified modules/classes/methods.
5. Direct and indirect callers.
6. Called or added dependencies.
7. Data crossing boundaries.
8. Side effects: databases, events, caches, notifications, external APIs.
9. Tests and contracts protecting behaviors.
10. Related telemetry or incidents.

Example—adding tenant-specific eligibility:

~~~mermaid
flowchart TD
    R["Requirement: per-tenant eligibility"] --> U["Enrollment use case"]
    U --> C["EnrollmentController"]
    U --> S["EnrollmentService"]
    S --> P["EligibilityPolicy"]
    P --> T["TenantPolicy"]
    S --> DB["EnrollmentRepository"]
    S --> E["Event Publisher"]
    P --> TEST["Policy tests"]
    T --> CONTRACT["Tenant contract"]
~~~

The map clarifies which module owns the policy, which callers need results, and whether the change forces multiple places to know the same rule.

### Do Not Rely Solely on the Diff's File List

A file absent from the diff can still be affected if its contract changes or callers misinterpret outputs. Conversely, a file in the diff might merely be formatted or renamed.

Read both the changed content and usage relationships.

## 5. Re-Evaluating Long Method Hypotheses

Long Method can gradually appear as new requirements add branches, validation, mapping, or side effects into an existing method.

After requirement changes, check:

- Did the method gain branches by user type or status?
- Do new blocks serve different business reasons?
- Are multiple I/O steps interleaved with pure computation?
- Is the same processing block repeated across multiple branches?
- Does a small policy tweak force edits across multiple spots in the method?
- Must tests construct excessive dependencies just to verify one rule?

### Example

Initially:

~~~ts
function calculateFee(enrollment: Enrollment): number {
  return enrollment.baseFee;
}
~~~

After adding multiple policies:

~~~ts
function calculateFee(enrollment: Enrollment): number {
  let fee = enrollment.baseFee;

  if (enrollment.tenantId === "T-1") {
    fee *= 0.9;
  }

  if (enrollment.learnerType === "SCHOLARSHIP") {
    fee = 0;
  }

  if (enrollment.course.isPremium) {
    fee += 25;
  }

  if (enrollment.region === "REMOTE") {
    fee += 10;
  }

  if (enrollment.paymentMethod === "INSTALLMENT") {
    fee += calculateInstallmentCharge(fee);
  }

  return Math.round(fee);
}
~~~

The method is not necessarily overly long yet, but its conditions may belong to tenant policy, scholarship policy, course pricing, regional fees, and payment policy. Verify whether the rules share invariants and application order.

### How to Verify

1. Group blocks by business decision.
2. Check data and collaborators each block uses.
3. Read requirement history to see why each branch was added.
4. Check if tests can verify each policy separately.
5. Confirm whether rule ordering is semantically significant.
6. If cohesion is distinct, consider Extract Method or Extract Policy.
7. Run tests to confirm ordering and fee outputs do not change outside approved updates.

Never split a method just to reduce line count. If branches implement one cohesive algorithm under one invariant, a longer, cohesive method can be clearer than many tiny helpers.

## 6. Re-Evaluating Large Class Hypotheses

Large Class commonly forms as a class absorbs capabilities across multiple requirements. One added method is insufficient evidence; inspect reasons to change and cohesion.

Review triggers:

- Different feature groups modify the same class.
- New fields serve only a subset of methods.
- Methods form distinct collaborator groups.
- One class mixes workflow orchestration, policies, mapping, and persistence.
- Multiple teams edit the class along separate roadmaps.
- Class tests require unrelated fixtures.

### Example of Shifting Responsibilities

A class initially manages enrollments. Later it gains:

- Eligibility and prerequisites.
- Payment capture and refunds.
- Certificate generation.
- Notifications.
- Reporting projections.
- Tenant configuration.

Review should ask whether this is an intentional aggregate/application coordinator or unrelated capabilities bundled into one class.

### How to Verify

- Tabulate methods, fields, and the business groups using them.
- Identify which method groups change for the same request type.
- Identify which capability owns each invariant and piece of data.
- Count dependencies per method group, not just total dependencies.
- Check whether tests can construct minimal objects per responsibility.
- Check whether callers need the entire public API of the class.

If groups have separate data and lifecycles, consider Extract Class or capability modules. If the class is a thin façade with clear coordination responsibility, a high method count may not be an issue.

## 7. Re-Evaluating Duplicate Code When Rules Change

A new requirement can expose logic copies that previously went unnoticed.

For example, an eligibility rule initially lived only in a controller. After adding an admin job and an event consumer, the team copied the rule into both places. When the condition changed, three implementations had to be updated together.

### New Signals

- One bug fix must be applied across multiple files.
- A new field or status is added to multiple mappers/switches.
- Tests across modules share identical setups and assertions.
- A rule is updated with identical diffs in multiple places.
- Implementations begin drifting apart after several changes.

### Semantic Verification

Syntactic similarity does not guarantee identical meaning. Before merging, compare:

- Input preconditions.
- Processing order.
- Invariants.
- Permissions and tenant scope.
- Error behavior.
- Lifecycles and data sources.
- Change frequency.
- Consumers and owners.

If semantics match with a logical owner, consider Extract Function, Policy, or Module. If rules already differ by domain, keep them separate and name them clearly to prevent wrong consolidation.

## 8. Re-Evaluating Feature Envy After Ownership Shifts

Feature Envy can appear when a method resides outside the owner of the data or behavior it uses most.

Structural changes can shift ownership:

- A model moves to another package.
- A field becomes a value object.
- A policy moves into a new service.
- An aggregate is split.
- A module takes over invariants previously checked by an application service.

Following these shifts, old methods may keep calling numerous getters or reading data from the new module.

### Example

~~~ts
class EnrollmentSummary {
  calculateDiscount(learner: Learner): number {
    if (learner.membership.level === "GOLD") {
      return learner.membership.discountPercent;
    }

    if (learner.completedCourses.length >= 10) {
      return 15;
    }

    return 0;
  }
}
~~~

If discount policy belongs to learner membership or domain eligibility, this method may be misplaced. However, if `EnrollmentSummary` merely builds a view model across multiple aggregates, coordinating here may be reasonable.

### How to Verify

- Determine who owns the invariant.
- Check how much data the method reads from other objects.
- Verify whether the target object has appropriate behavior to make the decision.
- Check if Move Method introduces reverse dependencies or unnecessary I/O.
- Ensure application orchestration is not forced into entities.
- Check transaction and aggregate boundaries.

Move Method fits when the behavior belongs to the target object and respects dependency direction.

## 9. Re-Evaluating Shotgun Surgery After Adding Capabilities

Shotgun Surgery occurs when a single business change forces edits across many scattered locations. After adding a capability or new consumer, check whether one type of change touches too many files.

For instance, adding a `WAITING` status forces edits in:

~~~text
EnrollmentStatus
EnrollmentService
EnrollmentController
PaymentAdapter
NotificationHandler
CertificateService
EnrollmentReport
AdminJob
~~~

This can be legitimate because distinct boundaries must react differently. It becomes a risk when the same rule or mapping is duplicated across places, or when no clear owner governs state transitions.

### How to Verify

1. Pick a concrete business change.
2. List files/modules that actually must change.
3. Group them by responsibility and boundary.
4. Separate adapters from policy holders.
5. Compare with similar past changes.
6. Check whether one rule must be edited repeatedly across modules.
7. Check whether contracts/events can reduce cross-module knowledge of internals.

Do not aim to minimize file count at all costs. A cross-layer change legitimately spans files; the goal is for each file to change for a clear responsibility without duplicating policies.

## 10. Smells Can Relocate After Refactoring

After fixing one smell, risks can transform:

- Long Method is split into helpers, yet the class still holds too many responsibilities.
- Large Class is split into small classes, yet they chat excessively and create Inappropriate Intimacy.
- Duplicate Code is moved into a utility, yet the utility becomes a Large Class or overly broad abstraction.
- Feature Envy is resolved via Move Method, yet the moved method couples a domain object to a repository.
- Shotgun Surgery drops in one file group, yet every change now hits one central façade.
- A dependency cycle is broken, yet the new API leaks internal module details.

Therefore, post-refactor reviews must evaluate both the **original smell** and **newly introduced risks**.

### Relocation Examples

| Before Refactor | Change | Risks to Re-Review |
| --- | --- | --- |
| Long Method | Extract multiple helpers | Helper fragmentation, cohesion |
| Large Class | Split into multiple services | Coupling, call chains, ownership |
| Duplicate Code | Create shared utility | Overly broad abstraction, change coupling |
| Feature Envy | Move Method | Dependency direction, I/O inside domain |
| Shotgun Surgery | Add event or façade | Contract drift, central coordinator hotspot |

## 11. Re-Evaluating Architectural Assumptions

A smell sometimes emerges simply because old assumptions no longer hold.

Examples:

- Previously single-tenant, now multi-tenant.
- Previously one payment provider, now multiple providers.
- Previously synchronous processing, now event-driven.
- Previously one team owned the whole module, now multiple teams co-develop.
- Previously small data, now millions of records.
- Previously internal-only API, now external consumers.

When assumptions shift, revisit:

- Who owns data?
- Who owns rules?
- Which boundaries are stable?
- Which consumers depend on contracts?
- Is versioning needed?
- Have transaction/consistency models changed?
- Which modules have independent reasons to change?
- Which parts must deploy together?

Do not defend a structure solely because it worked once. Nor redesign the entire system over one new requirement; pinpoint which assumption actually broke.

## 12. Using Fresh Evidence Instead of Repeating Old Remarks

A valuable review cites current evidence:

| Source | Question to Answer |
| --- | --- |
| Requirement/issue | Why did behavior or scope change? |
| Diff/commit | Which logic was added, removed, or moved? |
| Callers/call graph | Who invokes the new behavior? |
| Dependency graph | Did dependency direction change? |
| Git history | Do similar changes repeat across multiple places? |
| Tests | Which outcomes are protected or missing? |
| Static analysis | What are current complexity, duplication, and coupling? |
| Runtime telemetry | Did errors, latency, retries, or queries change? |
| Incidents/defects | Do bugs recur in the same area or boundary? |
| Domain owner | Are rules and ownership semantically right? |

You do not need every source for every finding. Choose evidence directly tied to the hypothesis.

### Separating Observation from Inference

Example of good logging:

- Observation: the last three eligibility issues edited the same condition in `EnrollmentService` and `EnrollmentJob`.
- Inference: the rule may be implemented in two places.
- Evidence needed: compare diffs, tests, and policy owner.
- Interim decision: do not merge until identical semantics are confirmed.

This lets other reviewers challenge or supplement data instead of arguing by gut feeling.

## 13. Building a Post-Change Risk Matrix

Not every smell needs immediate action. Prioritize by impact and evidence.

A simple screening model:

\[
RiskPriority = Impact \times Likelihood \times Exposure
\]

Where:

- **Impact:** consequences if the smell causes defects or impedes change.
- **Likelihood:** probability of risk manifesting based on history and structure.
- **Exposure:** call volume, consumer count, or change frequency.

This is a discussion aid, not an exact statistical probability. A 1–5 scale per factor can help teams rank items if scales are defined consistently.

Example:

| Finding | Impact | Likelihood | Exposure | Relative Priority |
| --- | ---: | ---: | ---: | --- |
| Long Method in rarely used admin report | 2 | 3 | 1 | Low |
| Duplicate eligibility rule in API and job | 4 | 4 | 4 | High |
| Large Class in core enrollment workflow | 5 | 3 | 5 | High |
| Feature Envy in internal-only helper | 2 | 2 | 1 | Low |

Never use scores to automate decisions. A security or data-loss risk may demand top priority even when usage frequency is low.

## 14. Distinguishing Old Findings from New Smells

Each finding needs an identifier or description stable enough to compare across review cycles.

Record:

- When the finding was detected.
- Related code area and behavior.
- Initial evidence.
- Smell hypothesis.
- Responsible owner or team.
- Actions taken.
- Post-refactor evidence.
- Revisit conditions.

When code changes:

- If same root cause and same area, update the existing finding.
- If different cause or responsibility, open a new finding.
- If the smell is gone, close the finding with evidence.
- If verification is no longer possible, set status to insufficient evidence or deferred—do not mark resolved.

Avoid creating duplicate findings for the same root cause. At the same time, do not lump distinct smells together merely because they sit in the same class.

## 15. Reviewing Right Inside the Pull Request

Pull requests are an ideal moment to spot whether a change introduces or worsens a smell.

Reviewers can ask:

### About Responsibilities

- Does the new class/method have one clear reason to change?
- Was logic belonging to another domain added here?
- Must callers know too many internal details?
- Do new dependencies point in the right direction?

### About Duplication

- Does the new rule already exist elsewhere?
- Do the two snippets share semantics?
- Will future changes force editing multiple copies?

### About Change Propagation

- Does a small feature touch many packages?
- Do modified files share an owner or invariant?
- Can the policy sit behind a stable boundary?

### About Tests and Operations

- Do tests protect new branches and existing behavior?
- Did error handling or side effects change?
- Is telemetry enough to detect regressions?
- Are performance or concurrency affected?

Do not turn checklists into a demand that every PR answer dozens of questions. Pick questions matching the change type and actual risk.

## 16. Reviewing After Requirements Change

When requirements change, re-read relevant findings using this process:

1. Summarize the new requirement and what it replaced.
2. Identify invariants preserved, added, or removed.
3. Locate related use cases and modules.
4. Inspect diffs and new callers.
5. Check whether rules were copied to new consumers.
6. Assess whether classes/methods absorbed new responsibilities.
7. Verify tests reflect the new semantics.
8. Update findings, priorities, and owners.
9. Choose refactor, monitor, or keep with rationale.
10. Record future revisit triggers.

For instance, adding tenant-specific pricing can cause pricing rules to be copied into APIs, background jobs, and reports. Identify a policy owner and adapters calling it, rather than merely grepping for the word "pricing."

## 17. Reviewing After Architecture Changes

After splitting modules, adding services, or reversing dependencies, verify:

- Are new boundaries reflected in package/import graphs?
- Did any new dependency cycles emerge?
- Did a shared utility become a dumping ground for policies?
- Are internal module APIs leaking outward?
- Do multiple adapters duplicate contract mappings?
- Were extra call chains or remote round-trips introduced?
- Do architecture/contract tests protect boundaries?
- Are data ownership and error mapping clear?

An architectural refactor can eliminate an old smell while introducing module-boundary risks. Reviews must trace the full dependency path and consumers, not only moved files.

## 18. Reviewing After Dependency or Framework Changes

Dependency upgrades can alter:

- APIs and types.
- Error semantics.
- Default timeouts/retries.
- Serialization.
- Threading/concurrency.
- Lazy/eager loading.
- Resource lifecycles.
- Logging and telemetry.
- Performance profiles.

After upgrading, do not assume old findings still apply. For instance, a wrapper once needed due to missing SDK features may become a Middle Man once the new SDK supports that API cleanly. Conversely, a once-sufficient abstraction may become too thin when the new dependency shifts semantics.

Read migration guides, diffs, and project contract tests; verify runtime behavior with tests/telemetry.

## 19. Reviewing When Data or Load Grows

A structure that works at small scale can expose flaws as data grows.

Triggers:

- Dataset multiplies severalfold.
- Queries hit limits.
- Batch durations lengthen.
- Queue lag grows.
- p95/p99 latency climbs.
- Memory peaks or GC spikes.
- Multi-tenant concurrency increases.
- Concurrent callers grow.

Potentially related smells:

- Long Method containing multiple loops or data branches.
- Large Class holding multiple collections/caches.
- Duplicate Code causing each consumer to issue separate queries.
- Feature Envy causing repeated cross-aggregate data reads.
- Shotgun Surgery forcing schema changes across many mappers.

Use profilers, query traces, and representative workloads to confirm. Never conclude a smell solely from rising latency; the cause may be database indexes, network, capacity, or configuration.

## 20. Reviewing After Incidents or Recurring Bugs

Incidents are strong triggers to re-examine design, yet not every incident stems from a code smell.

After an incident:

1. Establish the timeline and impacted behavior.
2. Locate relevant entry points and dependencies.
3. Read the code and tests as they stood at incident time.
4. Check whether the flaw repeats across callers/modules.
5. Check whether small edits forced multi-site updates.
6. Identify root cause: logic bug, contract, data, config, capacity, or ownership.
7. Log a smell only when structural evidence shows elevated risk.
8. Propose tests/observability to detect sooner next time.

For instance, a payment timeout may come from an external provider outage. If the service catches all exceptions and returns `false`, that signals vague contracts and mixed error handling. Yet a single timeout incident does not prove Large Class or Shotgun Surgery.

## 21. Reviewing After Ownership or Team Changes

When team ownership shifts, a once-smooth boundary can become hard to maintain.

Check:

- Who is accountable for policies?
- Who reviews public contract changes?
- Which consumers need notice on schema changes?
- Must any module know another team's implementation details?
- Is shared code edited by many teams with no owner?
- Is duplication emerging because teams are unaware of shared implementations?
- Has one class become the intersection of multiple roadmaps?

The goal is not optimizing code mechanically to match an org chart. Check whether boundaries reflect capability ownership and realistic coordination overhead.

## 22. Knowing When to Close a Finding

A finding can close when current evidence shows the root cause is resolved or no longer poses risk within agreed scope.

Examples:

- Long Method: steps extracted by responsibility, tests preserve behavior, remaining method coordinates cleanly.
- Large Class: capabilities have separate owners, callers use clear APIs, old class no longer bundles independent reasons to change.
- Duplicate Code: shared rule has one owner, consumers share the contract, tests confirm semantics.
- Feature Envy: behavior moved to invariant owner or clear rationale supports keeping in application service.
- Shotgun Surgery: changes of the same kind no longer require repeating policy edits across sites; remaining adapters have clear roles.

Never close solely because:

- A file was renamed.
- LOC dropped.
- The finding moved to a different backlog.
- A new test passed without checking the relevant behavior.
- Nobody mentioned the finding lately.
- The finding's author left the team.

Record post-change evidence and remaining limitations.

## 23. When to Keep As-Is and Accept a Smell

Not every smell warrants immediate refactoring. Keeping as-is can fit when:

- The area rarely changes and sees low usage.
- Risk is low compared to refactor cost.
- Two similar snippets have differing semantics.
- A large façade is an intentional boundary well protected by tests.
- A long method is linear, cohesive, and easy to test.
- Splitting modules would introduce disproportionate network boundaries or operational cost.
- A larger planned change will soon replace the area.

A decision to keep must record:

- Finding and evidence.
- Current impact.
- Why refactoring is deferred.
- Accepted risk.
- Triggers that will prompt re-review.
- Accountable person or team.

Conditional acceptance keeps the backlog from turning into an unprioritized smell dump.

## 24. Establishing an Appropriate Review Cadence

Combine event-driven reviews with periodic reviews.

| Cadence | Scope | Goal |
| --- | --- | --- |
| Every pull request | Impacted code | Prevent new smells or worsening existing risks |
| After major requirements | Related capabilities | Verify new responsibilities and rules |
| After architecture changes | Module boundaries/dependencies | Verify ownership and coupling |
| After recurring incidents | Bug area and callers | Find structural causes if present |
| Quarterly or major release | Hotspots/open findings | Revisit priority and evidence |
| On owner/team changes | Cross-team boundaries | Verify contracts and responsibilities |

This is a suggested cadence. Small teams may review during planning or release reviews; high-risk systems may trigger reviews automatically on dependency upgrades or incidents.

Do not review the whole repository on a rigid schedule without concrete questions. Focus on hotspots, core capabilities, and high-impact findings.

## 25. Tracking Drift Without Making Metrics the Goal

Several signals help spot design drift:

- Rising change frequency and churn in the same class.
- Co-change expanding across multiple packages.
- Rising caller or collaborator counts.
- Rising complexity and branch counts.
- Tests requiring more mocked dependencies.
- Rising mapping errors or unhandled states.
- Rising file count edited per similar requirement.
- Rising p95/query counts after structural changes.
- More teams modifying the same module.

Interpret these signals in context. Never set quotas like "max 5 methods per class" or "max 3 files per feature" without domain justification.

Metrics are helpful when prompting questions, comparing trends, and locating areas to inspect. Metrics turn counterproductive when teams optimize numbers rather than lowering cost of change.

## 26. Post-Change Review Record Template

~~~text
Review ID:
  [...]

Trigger:
  [requirement / architecture / dependency / data scale / incident / ownership]

Change summary:
  [...]

Old assumptions:
  [...]

New assumptions:
  [...]

Scope:
  [capability, module, class, callers]

Evidence:
  [diff, issues, call graph, tests, telemetry, incidents]

Findings revisited:
  [...]

Smells still valid:
  [...]

New or relocated smells:
  [...]

Closed findings:
  [post-change evidence]

Accepted risks:
  [...]

Decision:
  [refactor / monitor / defer / keep]

Owner:
  [...]

Next review trigger:
  [...]

Limitations/unverified:
  [...]
~~~

Keep records concise yet complete enough for the next reviewer to understand why findings were kept, fixed, or closed.

## 27. Workflow After Every Major Change

~~~mermaid
flowchart TD
    A["Requirement or structure changes"] --> B["Identify trigger and affected assumptions"]
    B --> C["Map callers, modules, data, and dependencies"]
    C --> D["Gather diffs, tests, history, and telemetry"]
    D --> E["Re-evaluate old smells and check for new ones"]
    E --> F{"Is evidence strong enough?"}
    F -- "Not yet" --> G["Log gaps and verification triggers"]
    F -- "Yes" --> H{"Is risk worth addressing now?"}
    H -- "No" --> I["Accept conditionally and schedule revisit"]
    H -- "Yes" --> J["Pick small refactor and protective tests"]
    J --> K["Re-measure and update findings"]
    G --> L["Save review record"]
    I --> L
    K --> L
~~~

Execution steps:

1. Record the trigger and new requirement/architecture decision.
2. Identify which old assumptions no longer hold.
3. Map affected code areas, callers, and dependencies.
4. Gather fresh evidence from diffs, issues, tests, history, and telemetry.
5. Re-read old findings without assuming they remain valid.
6. Check for new signals in changed areas and consumers.
7. Separate symptoms, root causes, and false positives.
8. Prioritize by impact and exposure.
9. Choose refactor, monitor, defer, or keep.
10. Record owners, tests, and revisit triggers.
11. After changes, update finding statuses with evidence.

## 28. Practice Exercise: Reviewing After Adding Tenants and Event Consumers

An enrollment system originally had one tenant and one HTTP controller. Over two releases, the system added:

- Tenant-specific eligibility.
- An admin job confirming bulk enrollments.
- An event consumer receiving payment results.
- Asynchronous notifications and certificates.
- A report service reading status from a read model.

The team observes these signals:

| Observation | Initial Question |
| --- | --- |
| `EnrollmentManager` gained many methods | Large Class or coordinating façade? |
| Eligibility rule appears in controller and job | Duplicate Code or policy adapter? |
| Some methods read many fields from `TenantPolicy` | Feature Envy or application orchestration? |
| Adding a status edits 6 modules | Shotgun Surgery or boundaries needing distinct reactions? |
| `confirmEnrollment` has many branches | Long Method or workflow with clear steps? |

### Questions

1. Which changes act as triggers to revisit old findings?
2. How was the assumption "one tenant, one caller, synchronous processing" invalidated?
3. How would you map callers, modules, events, and data ownership?
4. What evidence distinguishes Large Class from an intentional coordinating façade?
5. How do you compare eligibility rules across controller and job to verify Duplicate Code?
6. What must be checked before applying Move Method out of `EnrollmentManager` for Feature Envy?
7. Does modifying six modules on status addition prove Shotgun Surgery? Name additional evidence to look for.
8. What new contract or mapping smells can an event consumer introduce?
9. Which old findings can close after changes? What are the closing criteria?
10. If ownership evidence is lacking, which state should the finding hold and how should the next review trigger be set?
11. Pick one small refactor, specify behavior-protecting tests, and name metrics to track.
12. Write a short review record containing trigger, evidence, decision, owner, and revisit condition.

### Reference Solutions

- Triggers include new tenants, new callers, async events, read models, and shifting ownership.
- Old assumptions no longer suffice: multiple tenants carry distinct policies; multiple entry points invoke the same use case; some side effects are no longer synchronous.
- The map must cover controller, job, payment consumer, policies, repositories, event schemas, notifications, certificates, and reports.
- A façade can orchestrate multiple capabilities yet should not own unrelated policies.
- Duplicate Code requires comparing semantics, conditions, error handling, and tests; matching method names are insufficient.
- Move Method requires checking invariants and dependency direction; avoid letting entities invoke repositories or remote APIs.
- Six modules may be valid adapters; Shotgun Surgery is stronger when the same rule is duplicated and edited repeatedly.
- Event consumers can introduce Duplicate Code in mappings or Inconsistent Interfaces if contracts drift.
- Findings close only when behaviors have owners, protective tests, and post-change evidence.
- When ownership is unclear, keep status at insufficient evidence and trigger revisit once the domain owner confirms.
- A small refactor can extract a shared `EligibilityPolicy` with contract tests for controller/job; track how many places implement the rule and how many files change on the next policy update.

## 29. Common Review Mistakes

### 29.1. Treating Checklists as Rigid Laws

Checklists aid questioning, not replace domain understanding. Never conclude a smell solely because LOC or method counts cross a threshold.

### 29.2. Reviewing Only Files in the Diff

Unmodified callers or consumers can still break from contract changes. Track boundaries and usage.

### 29.3. Keeping Old Findings Without Re-Checking

Findings may have expired or relocated. Inspect current code and fresh evidence.

### 29.4. Closing Findings Simply Because a Refactor Merged

Merging does not prove risk dropped. Verify tests, structure, and post-change behavior.

### 29.5. Splitting Classes to Polish Metrics

Many small classes can raise coupling, indirection, and coordination cost. Verify ownership and cohesion.

### 29.6. Merging All Similar Logic

Two rules may match syntactically yet differ in policy. Compare semantics before building abstractions.

### 29.7. Blaming Individuals or Teams

Smells reflect structural and evolutionary conditions. Focus reviews on systemic causes, contracts, and ownership.

### 29.8. Omitting Revisit Triggers

Deferred findings without triggers get forgotten. Explicitly note which change prompts re-review.

## 30. Takeaways

**Reviewing code smells is an ongoing design-maintenance practice as the product evolves—not a one-off cleanup.** Requirements, architecture, data, dependencies, ownership, and operational load can cause smells to emerge, disappear, or relocate.

Before every major change, ask:

1. **Which old design assumptions just changed?**
2. **Which callers, data ownership, and dependency boundaries are affected?**
3. **Are old findings still supported by current evidence?**
4. **Did the new change introduce Long Method, Large Class, Duplicate Code, Feature Envy, or Shotgun Surgery elsewhere?**
5. **Have we separated symptoms from root causes and false positives?**
6. **Is the risk big enough to refactor now, or should it be monitored conditionally?**
7. **Who owns the decision and what event triggers the next review?**

A good review leaves verifiable decisions: which evidence was used, which smells remain valid, what improved, which risks were accepted, and when to revisit. **Sustainable design is maintained through timely, contextual, evidence-based reviews.**
