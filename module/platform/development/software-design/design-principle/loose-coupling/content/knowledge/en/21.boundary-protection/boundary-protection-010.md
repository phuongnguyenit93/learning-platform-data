# Reviewing Architectural Exceptions by Owner and Rationale

Architecture rules help preserve boundaries between packages and modules: the domain does not depend on adapters, the application does not call vendor SDKs directly, modules use only published APIs, and the dependency graph has no unintended cycles. In real codebases, however, a dependency occasionally falls outside the general rule for a specific reason: a framework requires reflection, code is auto-generated, an adapter must use an infrastructure library, or a legacy part cannot be separated immediately.

An architectural exception can be managed safely only when you know **who is accountable, what problem the exception exists to solve, what the exact scope is, and when it must be reviewed again**. Simply adding packages to an allowlist or skipping entire rules to keep builds green turns exceptions into the default path. New dependencies can slip through the same opening unnoticed, gradually eroding architectural boundaries.

In loose coupling design, exceptions must be treated as decisions with an owner and lifecycle. Some exceptions are well-justified long-term architectural choices; others are temporary technical debt requiring a removal plan. Both need to be documented, bounded, and reviewed against evidence.

After this lesson, you will be able to:

- Distinguish intentional architectural exceptions from unaddressed violations.
- Record owner, rationale, scope, risks, and controls for each exception.
- Evaluate long-term exceptions and temporary exceptions using appropriate criteria.
- Restrict allowlists in architecture tests so dependency permissions do not expand unexpectedly.
- Review exceptions on schedule, when owners or architectures change, and before expiration.
- Close exceptions by removing dependencies, updating rules, or re-approving evidence-backed decisions.

## 1. Why Must Exceptions Be Managed?

An architectural rule typically describes what holds true for most of the codebase. For example:

- Domain does not depend on Spring, JPA, or adapters.
- Application depends only on domain and the ports it owns.
- Adapters implement ports without letting application import concrete implementations.
- Other modules access only published API packages.
- Packages within the same layer do not form dependency cycles.

Yet some situations require separate evaluation. A persistence adapter may need JPA annotations; a reflection-using module may need to open a package to a framework; auto-generated code may reference runtime APIs; a legacy module might not be able to decouple dependencies within a single release.

If every exception is forbidden, teams may invent hard-to-control workarounds or delay necessary changes. If exceptions are granted without limits, architecture rules become mere formality. Exception management creates balance: permitting justified cases, keeping scope small, and requiring accountable owners to track impact.

```mermaid
flowchart TD
    Violation[Architecture rule detects dependency] --> Assess[Assess need and impact]
    Assess -->|No valid rationale| Fix[Fix dependency per architecture]
    Assess -->|Justified and controllable| Record[Record exception and owner]
    Record --> Limit[Restrict source, target, and rule]
    Limit --> Review[Review by milestone or event]
    Review -->|No longer needed| Remove[Remove exception]
    Review -->|Still needed, with evidence| Renew[Re-approve with expiration/rationale]
    Renew --> Review
```

An exception does not mean architecture no longer matters. It is a decision that, within a defined scope, a specific benefit or constraint takes precedence over the general rule, paired with responsibility for controlling consequences.

## 2. Distinguishing Approved Exceptions from Unaddressed Violations

These two states may look identical in a dependency graph, yet differ in accountability.

| State | Characteristics | Handling |
|---|---|---|
| Unaddressed violation | Rule-breaking dependency with no evaluation or owner | Create remediation work; do not auto-add to allowlist |
| Temporary exception | Current rationale, small scope, has owner and review milestone | Track as time-bound technical debt |
| Long-term architectural exception | Accepted as part of design, with clear rationale and stable owner | Document architectural decision, enforce limits, review when context shifts |
| Expired exception | Past deadline, owner left responsibility, or rationale no longer holds | Re-evaluate; remove or re-approve before continuing |

Do not turn every old violation into an exception merely because fixing it is hard. A long-standing dependency does not automatically become valid. Check whether it genuinely serves an architectural need, can be replaced with a port/adapter, and what the ongoing risk cost is.

Conversely, an intentionally designed dependency should not be treated as a bug simply because it mismatches an overly simplistic rule. In that case, refine how the rule is expressed to separate allowed boundaries from unintended dependencies rather than disabling rules broadly.

## 3. Who Is the Owner and What Are Their Responsibilities?

Every exception needs an owner capable of monitoring and making decisions. The owner is typically the team owning the module or component creating the dependency. For exceptions affecting multiple modules, there may be a primary owner and co-owners/consulted parties.

The owner is responsible for:

- Explaining the need and rationale for the dependency.
- Identifying affected code, packages, modules, and rules.
- Assessing risks to modifiability, testability, security, and operations.
- Maintaining compensating controls and related tests.
- Tracking expiration dates or review conditions.
- Proposing removal, narrowing, or continuation of the exception based on evidence.
- Handing over ownership when teams or module structures change.

The owner does not have to be the person who originally wrote the line of code. An individual may act as technical point of contact, yet accountability should attach to the owning team or unit so the exception is not forgotten during staffing changes.

If no owner can be identified, the exception is not ready for approval. Avoid writing `team TBD`, `developer`, or `anyone` and treating that as complete ownership. Find the team responsible for the source package or module and get their confirmation.

## 4. Recording Concrete Rationale, Not Generic Explanations

The rationale must answer: why does this dependency need to exist, and why is a lower-coupling alternative not yet viable in the current context?

Weak rationales:

- "For convenience."
- "The code already worked like this before."
- "The framework requires it."
- "Removing it breaks the build."
- "No time to refactor yet."

Those statements fail to specify technical conditions, scope, or consequences. If a framework genuinely requires a dependency, specify which capability is needed, which package is affected, and whether the framework offers a narrower configuration option.

A stronger rationale is structured:

1. **Need:** which operation or capability requires this dependency?
2. **Context:** which module, framework, or operational constraint creates the need?
3. **Alternatives considered:** which ports, adapters, mappings, reflection boundaries, or structural changes were evaluated?
4. **Why not chosen now:** which cost, technical limit, or risk makes alternatives unsuitable currently?
5. **Impact:** what parts are affected if the dependency changes or stops working?

Example: "The persistence adapter requires `jakarta.persistence` to map entities and implement repositories via ORM. The dependency is confined to package `adapter.persistence`; domain models carry no JPA annotations and application calls only the `OrderRepository` port. When changing ORMs, only the adapter needs modification." This rationale has clear scope and controls.

## 5. Minimum Information in an Exception Record

A record sufficient for review should capture the fields below. It can live in an ADR, issue, architecture management tool, or metadata format used by the team; this lesson does not mandate a specific file format.

| Field | Required Information |
|---|---|
| ID | Unique identifier referenced in reviews, CI, and discussions |
| Rule | Which architectural rule is exempted or adjusted |
| Source | Package/class/module initiating the dependency |
| Target | Package/module/API that source is allowed to depend on |
| Owner | Accountable team; optionally accompanied by a technical contact |
| Rationale | Need, context, and reason for choosing this option |
| Alternatives | Lower-coupling options considered and why not chosen |
| Risk | Impact if the dependency changes or is misused |
| Controls | Limiting measures and compensating checks |
| Status | Proposed, accepted, temporary, expired, removed, or equivalent |
| Created/reviewed | Creation date and most recent review date |
| Review/expiry | Review date or condition under which the exception expires |
| Evidence | ADR, issue, tests, metrics, or supporting documentation |

Not every exception needs a lengthy document. However, do not omit owner, scope, rationale, risk, and review mechanism. Without those details, future reviewers cannot tell whether the exception remains valid or is just an artifact of an old decision.

## 6. Restricting Source and Target Scope

An exception must specify precisely which dependency is allowed. Avoid broad descriptions like:

- "All of application may import infrastructure."
- "Package `common` may use any framework."
- "Skip the rule for the orders module."
- "Allow any class in module A to depend on module B."

Specify the narrowest possible scope: source class or package, target package/API, dependency type, and specific rule. If only one adapter needs a persistence library, do not open permissions for all of domain or application.

Scope example:

```text
Rule: DomainMustNotDependOnPersistenceFramework
Source: com.acme.orders.adapter.persistence.. 
Target: jakarta.persistence.. 
Purpose: ORM mapping inside persistence adapter
```

The example illustrates an allowed dependency inside the persistence adapter. If the original rule banned the entire `jakarta.persistence` namespace across all packages, update the rule to express clearly that the adapter package may use it while domain remains forbidden. Do not add all of `jakarta.persistence..` to a global allowlist.

Scope must also avoid ambiguity around transitive dependencies. If source imports an API facade yet the facade exposes vendor types in its signatures, consumers may still be coupled to the vendor. Reviews must inspect the public surface, not just a single import line.

## 7. Assessing Risk Before Approval

Risk depends on how widely the dependency can spread and how hard it is to reverse. A small exception inside an adapter usually has far less impact than domain depending on a framework or multiple modules directly accessing each other's databases.

Assessment questions:

- Does the dependency expose framework types or annotations through public APIs?
- Does it cause other modules to depend on internal implementations?
- Does it create package/module cycles or hinder independent builds?
- When upgrading the target, how many sources/modules must change?
- Does the dependency introduce security, access-control, or sensitive-data risks?
- Can existing tests swap the dependency for a fake or stub?
- If the target slows down or fails, do failures cascade to unrelated features?
- Can it be narrowed with an adapter, facade, port, or mapping?

A simple assessment scale:

| Level | Indicators | Handling |
|---|---|---|
| Low | Small scope, stable target, not leaked via API, covered by tests | Acceptable with owner and periodic review |
| Medium | Affects several consumers or increases upgrade cost | Requires controls, review milestone, and coupling-reduction plan |
| High | Inverts dependency direction, creates cycles, leaks frameworks into domain, or spans many modules | Prioritize architectural fix; consider only short-term exception with explicit approval |

Do not use risk scores as an automated formula. Risk levels should be explained in terms of real impact and agreed upon by the owner and architecture decision makers.

## 8. Compensating Controls

When an exception cannot yet be eliminated, reduce its ability to spread. Controls must match the dependency type.

Examples:

- **Adapter boundary:** confine framework imports to adapters, converting data to domain types before entering application.
- **Small public API:** do not export internal classes or vendor types in public signatures.
- **Contract tests:** verify the adapter implementation honors the port owned by application.
- **Architecture tests:** forbid any source other than the exempted package from using the target.
- **Version constraints:** pin or control versions of dependencies prone to breaking changes.
- **Isolation tests:** verify dependency failures do not affect unrelated workloads.
- **Documentation:** document semantics and limits of the exception in an ADR or module docs.
- **Monitoring:** track metrics if the exception introduces runtime dependencies or operational impact.

Controls require evidence. Writing "reviewed" without tests, rules, or recorded decisions is insufficient to protect boundaries long term.

## 9. Distinguishing Long-Term Exceptions from Temporary Exceptions

### Long-Term Architectural Exceptions

Some dependencies are a legitimate part of the architecture. For instance, persistence adapters need an ORM; HTTP adapters need a web framework; bootstrap needs Spring to wire beans. If a dependency sits at the right boundary and is designed cleanly, it can be a long-term decision.

Long-term exceptions need:

- Owner as the team owning the boundary.
- Rationale describing the dependency's role in the architecture.
- Bounded and verified source/target.
- Public APIs that do not leak implementations unintentionally.
- Triggers for review when frameworks, modules, or architecture change.

A short expiration date is not strictly needed for a stable decision, yet review triggers—such as framework swaps, build module splits, consumer expansion, or new APIs—are still necessary.

### Temporary Exceptions

A temporary exception usually represents technical debt: the dependency exists because refactoring takes multiple steps or requires compatibility with a legacy system.

It additionally needs:

- A concrete expiration date or review milestone.
- Follow-up tasks and completion criteria.
- An owner responsible for returning the exception to normal state.
- Measures preventing the dependency from spreading in the meantime.
- Escalation conditions if it cannot be completed on time.

If it expires before being fixed, do not renew automatically. The owner must present updated evidence, re-evaluate risk, and obtain a decision to continue. Repeated renewals without plan adjustments signal that exceptions are being used to hide technical debt.

## 10. Example: Valid Exception for a Persistence Adapter

Suppose an architecture rule requires domain not to depend on JPA. `JpaOrderRepository` inside `adapter.persistence` needs `jakarta.persistence` for entity declarations and mapping.

This dependency is no reason to allow domain to import JPA. A sound boundary is:

```mermaid
flowchart LR
    Domain[Domain model] --> Port[OrderRepository port]
    Adapter[Persistence adapter] --> Port
    Adapter --> JPA[JPA / ORM]
```

The port belongs to application/domain and uses only domain types. The adapter uses JPA externally and converts to domain objects. If rules allow adapters to use JPA, that is part of the defined architecture; it does not necessarily have to be logged as a violation waiver.

If current rules forbid JPA across the entire codebase, refine the rule to distinguish layers instead of adding a vague exception for "orders module." A specific exception can be recorded when a migration or integration class outside regular adapters needs JPA for a limited time.

Key takeaway: do not label a boundary-compliant dependency as a "violation" solely because a rule is too coarse. Fix the rule model before creating waivers, so the exception list contains only genuine departures from policy.

## 11. Example: Temporary Exception for a Legacy Module

Suppose `legacy.invoice` directly imports `com.vendor.tax.TaxClient`. The new architecture requires the application module to call `TaxCalculationPort`, placing the vendor client inside an adapter. Migrating requires updating multiple callers and cannot finish in one release.

A temporary exception can be recorded as:

```yaml
id: ARCH-EX-014
rule: ApplicationMustNotDependOnVendorSdk
source: com.acme.legacy.invoice.. 
target: com.vendor.tax.. 
owner: team-invoice
status: temporary
rationale: >-
  Legacy invoice flow uses TaxClient directly. Extracting an adapter requires
  migrating three callers and re-verifying tax rounding rules.
scope:
  allowed_source: com.acme.legacy.invoice.TaxCalculationFacade
  allowed_target: com.vendor.tax.TaxClient
controls:
  - Forbid other packages from importing the vendor SDK.
  - Contract tests preserve current tax calculation results.
  - Dependency may only be called through the designated facade.
review_owner: team-invoice
review_by: 2027-01-31
removal_condition: All callers use TaxCalculationPort.
```

This is an illustrative record example, not a requirement to create YAML files inside modules. In practice, store records in ADRs/issues or whatever exception-tracking mechanism the team has adopted.

This exception has narrow source scope, clear target, defined owner, testable rationale, and a removal condition. If another class begins importing `com.vendor.tax` directly, architecture tests must still catch the violation.

## 12. Owner-Led Exception Reviews

Reviews should not check only the `expiresAt` field. Owners must confirm the exception still serves its original need and controls remain active.

At each review, ask:

1. Does the current owner still own the source/module?
2. Does the original rationale still hold?
3. Has the source or target scope expanded?
4. Have new consumers or modules started depending on the exception?
5. Has risk changed due to framework upgrades, vendor swaps, or architectural shifts?
6. Are controls and architecture tests still running and effective?
7. Have previously unviable alternatives become feasible?
8. Is there evidence of removal progress if the exception is temporary?
9. Does ownership need reassignment or handover?
10. Is the next decision to keep, narrow, remove, or submit for re-approval?

Review outcomes should be logged concisely: date, reviewer/team, evidence, decision, and next action. No need to repeat the entire ADR if nothing changed; ensure others can understand why the exception continues to exist.

## 13. When to Trigger Out-of-Schedule Reviews?

Beyond periodic cycles, certain events warrant immediate review:

- Module owner or owning team changes.
- Source packages are split or moved to another module.
- Target dependency receives a major version upgrade or is deprecated.
- Framework changes reflection, proxy, or module-access mechanisms.
- A new package starts using an exempted dependency.
- Public API begins exposing target types.
- Architecture tests are modified, disabled, or given new ignore patterns.
- Incidents occur involving the dependency or cascading failures.
- A temporary exception nears expiration or its removal condition is met.
- A module is extracted into an independent service/library.

Event-driven reviews catch stale exceptions before they harden into hard-to-remove constraints.

## 14. Designing Allowlists in Architecture Tests

Allowlists may be necessary so specific packages can use dependencies forbidden by a general rule. However, an allowlist must represent the exact exception, not become a free-for-all import list.

Example general rule:

```java
@ArchTest
static final ArchRule domainMustNotDependOnSpring =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("org.springframework..");
```

If a migration class sits inside the domain package for historical reasons and is temporarily accepted, do not add all of `..domain..` to an allowlist. Consider moving the class to a migration package; if not yet possible, limit the exception to that exact class and record owner/rationale in the record.

A key principle is that the rule must keep blocking all other dependencies. You can write a separate test for permitted cases and a test forbidding the rest, or use narrow predicates excluding the exact source class. Exact syntax depends on the tool's API; verify the rule truly ignores only the approved dependency edge.

Avoid these approaches:

- Ignoring an entire source package because one class has an exception.
- Adding an entire target namespace to the allowed list for all packages.
- Disabling architecture tests upon violations.
- Using ignore patterns without explanations or owners.
- Checking only package names without inspecting transitive dependencies across public APIs.

## 15. Distinguishing Rule Fixes from Waivers

Sometimes a violation reveals that the rule models the architecture wrongly. For example, a rule forbids all adapters from depending on application, whereas ports and adapters requires adapters to implement application ports. That is no reason to create waivers for every adapter; fix the rule to reflect the right dependency direction.

Distinguish:

| Situation | Appropriate Action |
|---|---|
| Rule misstates the agreed architecture | Fix the rule and update architecture documentation |
| Dependency honors boundaries, yet rule is too broad | Narrow/adjust the rule by layer |
| One specific source needs an override due to temporary constraints | Create a waiver with owner, scope, and review deadline |
| Dependency lacks valid justification | Fix the code; do not create a waiver |
| Old exception is no longer needed | Remove dependency/allowlist and close record |

If every module needs the same exception, that signals either a flawed rule or a misplaced abstraction. Do not duplicate dozens of waivers instead of fixing the shared design.

## 16. When Owners Change or Become Inactive

Exceptions can be forgotten when teams reorganize, modules transfer ownership, or contacts leave the project. Ownership must therefore attach to the unit responsible for the source/module and include a handover process.

When owners change:

- Transfer the record to the new module-owning team.
- Confirm the new team understands the rationale and controls.
- Verify review/expiry dates remain sensible.
- Update contacts/owners in the tracking system.
- If no team takes ownership, flag it as needing an architectural decision rather than keeping the exception automatically.

A waiver list with no active owner is an operational risk. It can leave a sensitive dependency lingering for years with nobody knowing why.

## 17. Prioritizing When Many Exceptions Exist

Not all exceptions carry the same priority. Prioritize by impact and spread potential:

- Exceptions making domain depend on frameworks or vendor SDKs.
- Exceptions creating dependency cycles between modules.
- Exceptions exposing internal packages or sensitive data to many consumers.
- Exceptions affecting independent builds/releases or increasing runtime risk.
- Exceptions lacking owners or already overdue.
- Exceptions gaining new dependent consumers.

An exception backlog should reveal trends: whether counts are rising or falling, which packages accumulate exceptions, which rules break repeatedly, and which owners need support. Do not measure count alone; one major exception can be riskier than many minor ones.

## 18. Process for Approving a New Exception

When an architecture test detects a dependency and a developer believes an exception is needed:

1. **Confirm the violation.** Verify the exact source, target, and broken rule.
2. **Identify the owner.** Locate the team owning the source/module and relevant architectural owner.
3. **Describe the need.** State the required capability, context, and why the dependency must exist.
4. **Evaluate alternatives.** Consider ports, adapters, mappings, events, public APIs, or moving classes.
5. **Define scope.** Specify exact source, target, dependency type, and rule.
6. **Assess risk.** Examine impact on coupling, testability, security, builds, and operations.
7. **Set controls.** Restrict imports, add contract/architecture tests, and monitor if needed.
8. **Choose lifecycle.** Determine whether it is a long-term decision or a time-bound temporary waiver.
9. **Review and record decision.** Owner and architectural decision maker approve or reject based on evidence.
10. **Update automated checks.** Add a narrow exception only after approval; confirm rules still block all other cases.

Creating a waiver should not be the first step to turning CI green. First determine whether the dependency is justified and whether the boundary can be expressed better.

## 19. Periodic Review Process

A periodic review can follow this sequence:

1. Pull the list of active and soon-to-expire exceptions.
2. Group by owner, rule, source package, and target dependency.
3. Verify current owners and module statuses.
4. Compare actual scope against the original record.
5. Inspect related tests/metrics/incidents to verify controls.
6. Check architectural or dependency version changes since the last review.
7. Evaluate removal or narrowing options.
8. Decide to keep, fix, renew with rationale, or close.
9. Update the ADR/issue and next review milestone.
10. Remove allowlists or ignore entries once the exception is closed.

Review outcomes should be traceable from architecture test failures to decision records and owners. That helps reviewers understand why a dependency is permitted rather than guessing from an ignore line.

## 20. Closing Exceptions and Removing Allowlists

An exception is closed only when the dependency no longer exists or the architectural rule has been intentionally updated and approved. For temporary waivers, closure conditions may be:

- Callers have migrated to ports or public APIs.
- A new adapter wraps the legacy dependency.
- Source classes have moved out of inappropriate packages.
- Transitive dependencies have been removed or managed directly.
- Modules have been split and the dependency graph is cycle-free.
- Tests prove equivalent behavior and the rule no longer needs an ignore.

After editing code:

- Delete allowlist entries or ignore patterns.
- Re-run architecture tests across the full scope.
- Check that similar dependencies do not remain in other packages.
- Update the record with closure date and evidence.
- Preserve decision history so future engineers understand why the dependency once existed.

Do not leave closed waivers in an allowlist "just in case." Stale allowlists weaken regression detection and can be reused without review.

## 21. Signs That Exceptions Are Out of Control

Re-examine the process if you observe:

- Allowlists growing after every CI failure without matching records.
- Many exceptions citing generic reasons like "legacy" or "framework requirement."
- Missing owners, owners no longer on the team, or owners unaware of exceptions.
- Temporary waivers repeatedly renewed with zero progress.
- One exception permitting an entire package or namespace when only one class needs it.
- Architecture tests disabled or relaxed to meet deadlines.
- No metrics tracking active, expired, and removed exceptions.
- Teams unable to explain why a dependency is permitted.

These signs indicate exception management is turning into a rubber stamp for dependencies instead of boundary protection. Revisit rules, review workflows, and owner accountability.

## 22. Measuring Exception Management Quality

Metrics that help track health:

| Metric | Meaning |
|---|---|
| Active exceptions by rule/module | Identifies areas of concentrated coupling |
| Percentage of exceptions with active owners | Measures accountability |
| Overdue temporary exceptions | Spots neglected technical debt |
| Mean time from creation to closure | Indicates paydown speed for temporary exceptions |
| Number of renewals | Flags exceptions lacking realistic plans |
| New dependencies flowing through allowlists | Detects scope creep in exceptions |
| Exceptions closed after refactoring | Measures coupling reduction |

Do not game metrics by closing waivers on paper or merging them into one broad exception. Evaluate scope quality, controls, and evidence that dependencies were actually addressed.

## 23. Testing the Exception Process

Exception management should itself be verified as part of the architecture:

- A dependency inside approved scope does not fail CI.
- A new dependency outside scope still fails architecture tests.
- Expired or inactive exceptions are no longer allowlisted.
- Changes to source or target packages re-trigger accurate rule evaluation.
- Closing an exception and removing ignores does not expose unexpected dependencies elsewhere.
- Owners/rationales link to rules or records so reviewers can trace them.

When allowlists are config-driven, you can write tests validating manifest integrity: unique IDs, non-empty owners, non-excessive scopes, valid statuses, and non-overdue review dates. Keep tooling lightweight if a team only has a few exceptions; what matters is that the process does not rely on personal memory.

## 24. Comprehensive Example: Reviewing a Framework Exception

A package `com.acme.orders.domain` contains `LegacyOrderMapper`, which uses `org.springframework.beans.BeanUtils`. Architecture tests forbid domain from depending on Spring. The team proposes adding all of `org.springframework..` to the allowlist because "the mapper needs the framework."

The review should ask:

1. Does the mapper genuinely belong in domain, or is it a persistence/transport model conversion adapter?
2. Can it use constructor mapping or a pure Java mapper?
3. Is there any reason mapping must depend on Spring inside domain?
4. If it cannot move immediately, can the exception be narrowed to a single class?
5. Who owns the class and what is the plan to move it into an adapter?

A sound decision may be moving the mapper into `adapter.mapping`, where Spring dependencies are allowed; domain retains only models and invariants. If moving takes time, a temporary waiver permits only `LegacyOrderMapper` to reference `BeanUtils`, with owner `team-orders`, a migration issue, and a review milestone. All other domain classes remain blocked by the rule.

After migration, delete the waiver, re-run architecture tests, and record evidence. Never keep an old allowlist simply because it has existed for multiple releases.

## 25. Checklist for Reviewing an Exception

Before approving or renewing, reviewers can confirm:

- [ ] The violated rule is stated accurately.
- [ ] Source and target are restricted to specific packages/classes/modules.
- [ ] An active owner has confirmed accountability.
- [ ] The rationale explains technical need and context.
- [ ] Lower-coupling alternatives were considered.
- [ ] Risks to APIs, testability, security, builds, and operations were assessed.
- [ ] Controls and architecture tests are identified.
- [ ] Temporary exceptions have a review deadline and removal condition.
- [ ] Long-term exceptions have review triggers when architecture changes.
- [ ] The allowlist does not widen permissions to other sources/targets.
- [ ] Decisions and evidence are traceable.

Checklists support decisions without replacing understanding of the real dependency. If an important item cannot be answered, gather the information before approving.

## Key Takeaways

Architectural exceptions require an owner, concrete rationale, source/target scope, risk assessment, controls, and review date or condition. Distinguish long-term architectural decisions from temporary waivers; temporary waivers need plans and closure conditions. Before creating an exception, confirm the rule accurately models the architecture and whether the dependency can be routed properly via ports, adapters, or mappings. Allowlists must be narrow so they admit only the reviewed dependency edge while new cases still get caught by architecture tests. Review on schedule and when owners, modules, frameworks, or dependencies change; when no longer needed, delete the dependency along with ignores/allowlists and preserve closure evidence. Managing exceptions by owner and rationale keeps architectural boundaries explainable, testable, and evolvable rather than letting special cases silently become default coupling.
