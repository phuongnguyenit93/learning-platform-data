# Managing Existing Violations and Preventing New Violations

A long-lived codebase may have accumulated many dependency paths that cross module boundaries: controllers calling another module's repository directly, domain importing an SDK, a package accessing tables owned by another package, or a module using internal types instead of public contracts. These violations cause small changes to ripple widely, yet fixing all of them at once is often impractical because they are scattered and may serve critical business flows.

**Managing boundary violations** is the process of identifying, recording, prioritizing, and gradually reducing dependencies that break architectural rules. **Preventing new violations** means establishing mechanisms so subsequent changes do not worsen the situation: rules are checked automatically, exceptions have owners and expirations, and new modules must comply with boundaries from the outset.

In loose coupling design, the goal is not an idealized architecture diagram on paper. The goal is keeping each component changeable within its own responsibility while routing necessary dependencies through clear contracts. A practical strategy typically begins by establishing a baseline of the current state, locking the violation count so it cannot grow, and then addressing high-value groups one by one.

## 1. What Is a Boundary Violation?

Architectural boundaries specify which component owns a capability, data, or decision, and how other components are permitted to collaborate with it. A violation occurs when a consumer bypasses the published contract or depends on details that the owner needs freedom to change.

For example, the Order module needs to check inventory. Inventory's public contract provides a `reserve` operation. Yet Order imports `InventoryRepository` and updates the stock table directly:

~~~text
Order Module
    |
    +----> InventoryRepository ----> inventory tables
    |
    +----> Inventory public contract
                  |
                  v
             Inventory Module
~~~

The direct repository call bypasses ownership boundaries. Order can skip Inventory's allocation rules, locks, reservations, or auditing. When Inventory changes its schema or available-quantity calculation, Order must change too.

Common types of violations:

- Importing internal classes, entities, repositories, or packages of another module.
- Querying or writing directly to databases or tables owned by another component.
- Letting domain/application depend on specific SDKs, frameworks, or transports.
- Sharing mutable models that multiple modules modify simultaneously.
- Creating dependency cycles between packages or modules.
- Calling unpublished APIs or relying on unguaranteed initialization ordering.
- Passing internal exceptions, enums, or data types through public contracts.
- Using an adapter or shared utility to circumvent ownership rules.
- Creating temporary exceptions without an accountable owner or review date.

Not every cross-module import is a violation. Importing a published public contract can be valid collaboration. Distinguish permitted dependency paths from paths reaching into internal details.

## 2. Start with Testable Architectural Rules

You cannot manage violations if rules exist only in a few people's heads. Describe what is allowed and forbidden in concrete terms.

For example, a module structured with ports and adapters can apply these rules:

| Dependency Source | Dependency Target | Rule |
|---|---|---|
| Domain | Domain in same module | Allowed |
| Domain | Application in same module | Disallowed if inverting layering |
| Domain | Infrastructure, SDK, ORM | Forbidden |
| Application | Domain and public ports | Allowed |
| Application | Infrastructure implementation | Forbidden |
| Infrastructure | Public ports and required SDKs | Allowed |
| Order Module | Inventory public contract | Allowed |
| Order Module | Internal Inventory repository/entity | Forbidden |
| Shared kernel | Small agreed domain types | Allowed under control |
| Any module | Another module's database schema | Direct access forbidden |

Rules should answer:
- Which module owns the data and decisions?
- Which packages may consumers import?
- Which components may depend on frameworks or SDKs?
- When are synchronous calls, events, or read-model queries used?
- Are reverse dependencies or dependency cycles permitted?
- Who has authority to approve exceptions?

Avoid vague rules like "modules should be independent." Express them in detectable form: which package must not import which package, which module must not write to which schema, or which dependency types may only appear in the composition root.

## 3. Establishing a Baseline Before Fixing

In an existing codebase, the first check run may surface hundreds of violations. Turning all of them into build failures immediately can stall work or trigger rushed exemptions.

A baseline is a traceable snapshot of current violations at a point in time. It answers:
- How many violations exist?
- Which violations sit in which modules?
- Which dependency types are violated?
- Which files, packages, or dependency paths cause each violation?
- Which violations have been temporarily accepted?
- Which new violations appeared after the baseline?

A baseline record should have stable identifiers, such as rule ID plus source and target paths. Do not record only a total count, as counts can fall in one place and rise in another while dashboards appear unchanged.

Illustrative data structure example:

~~~json
{
  "baselineVersion": 1,
  "generatedAt": "2030-05-01T00:00:00Z",
  "violations": [
    {
      "id": "ARCH-ORDER-INV-001",
      "rule": "ORDER_MUST_NOT_IMPORT_INVENTORY_INTERNALS",
      "source": "modules/order/OrderService.ts",
      "target": "modules/inventory/internal/InventoryRepository.ts",
      "owner": "team-order",
      "status": "accepted-temporarily"
    }
  ]
}
~~~

Baselines must be generated by repeatable tools or queries. Record the tool version, rule set, and path normalization rules so future runs compare fairly.

A baseline is not an indefinite allowlist. It is a starting point to prevent violation counts from growing and track architectural debt paydown.

## 4. Using a Ratchet to Stop Things from Getting Worse

An effective strategy is a **ratchet**: retain known violations in the baseline, yet fail CI if a change introduces any new violation.

Workflow:

1. Run the architectural check suite on the main branch and save the baseline.
2. When a pull request changes code, re-run the same rule set.
3. Compare current findings against the baseline.
4. Allow merging if zero new violations appear and mandatory rules pass.
5. When an old violation is fixed, update the baseline to remove it.
6. Do not add new violations to the baseline simply to make the build green.

~~~text
                  Run architecture checks
                           |
                           v
                 Compare with baseline
                           |
               +-----------+-----------+
               |                       |
        New violations = 0       New violations > 0
               |                       |
               v                       v
          CI can pass             CI fails
               |
               v
      Remove fixed entries
        from baseline
~~~

You can set stricter thresholds for new modules: zero violations allowed. For legacy modules, a ratchet enables incremental improvement without forcing an immediate rewrite of the entire codebase.

Compare by stable violation IDs, not just total counts. If an old violation moves to another file, tools might treat it as a new violation; establish normalization rules or a process to verify ID changes. Conversely, do not make IDs so broad that a genuinely new violation gets mistaken for an old one.

## 5. Classifying and Prioritizing Violations

Not all violations carry equal risk. A wrong import in a test helper is far less dangerous than a cross-module data write path in a payment flow.

Evaluate along these dimensions:

- **Correctness impact:** can it bypass invariants, corrupt data, or create invalid states?
- **Propagation scope:** how many consumers or modules depend on that detail?
- **Change frequency:** do the source and target change frequently?
- **Business criticality:** does the violation lie in a critical flow?
- **Replaceability cost:** if the implementation changes, how many components need edits?
- **Operational/security risk:** does it broaden access permissions or create a shared failure point?

Example classification:

| Severity | Example | Action |
|---|---|---|
| Critical | Another module writes source data directly, bypassing monetary or permission controls | Block related changes and schedule priority remediation |
| High | Domain imports SDK or a module uses the owner's internal repository | Assign owner, target, and near-term milestone |
| Medium | Dependency cycle or shared mutable model usage | Split contracts, break cycle, and test |
| Low | Dependency on test utility or unstable helper package | Track and clean up when touching that code area |

Do not base severity solely on file count or refactoring difficulty. Tie each violation to potential consequences and blast radius.

## 6. Recording Controlled Exceptions

Some violations cannot be fixed immediately due to migration cost, vendor constraints, rollout risk, or legacy limits. Exceptions can be reasonable when transparent and time-bound.

An exception should include:
- Identifier or tracking ticket.
- Exempted architectural rule.
- Exact location and minimal exempted scope.
- Technical or business rationale.
- Accountable owner.
- Creation date and expiration/review date.
- Condition for removing the exception.
- Compensating controls while it exists.

Example:

~~~yaml
id: ARCH-EX-042
rule: ORDER_MUST_NOT_IMPORT_INVENTORY_INTERNALS
scope:
  - modules/order/legacy/LegacyStockBridge.ts
reason: "Legacy flow is migrating to InventoryPort tenant by tenant."
owner: team-order
createdAt: 2030-05-01
reviewBy: 2030-06-15
removalCondition: "All tenants use InventoryPort."
compensatingControl: "Read-only access; no direct writes."
~~~

Exceptions must be scoped to specific files, packages, or rules. Avoid exempting an entire module when only one legacy adapter temporarily crosses the boundary.

Expired exceptions should trigger CI warnings or failures per policy. Do not bulk-renew automatically without human review. If the rationale still holds, the owner must supply updated evidence and a new deadline.

## 7. Choosing Where to Block New Violations

Rules should be enforced as early and close to the change as possible.

Defense layers can include:

**Compile-time or module system.** Package exports, visibility, access modifiers, and project layout stop consumers from importing internal implementations.

**Architecture tests.** Tools checking dependency graphs, layering, package direction, cycles, and naming conventions.

**Static analysis/linters.** Rules banning package imports, forbidding namespace usage, or requiring dependencies to go through ports.

**CI gates.** Running mandatory rules on pull requests, comparing against baselines, and rejecting new violations.

**Code reviews.** Reviewers check ownership, contracts, and rationale for new dependencies; additional review for exceptions.

**Runtime/observability.** Logs, traces, and audits detect data access or communication paths that bypass designed contracts.

Do not rely solely on manual code reviews for rules that can be automated. Likewise, do not rely solely on linters when boundaries involve semantics such as data ownership, atomicity, or event ordering.

## 8. Automating Dependency Rule Tests

For example, an architecture test can ensure domain does not import infrastructure:

~~~ts
import { describe, expect, it } from "vitest";
import { findImports } from "./architecture-test-support";

describe("architecture boundaries", () => {
  it("keeps domain independent from infrastructure", async () => {
    const imports = await findImports("src/domain");

    const forbidden = imports.filter(item =>
      item.target.startsWith("src/infrastructure/")
    );

    expect(forbidden).toEqual([]);
  });
});
~~~

This is illustrative pseudo-code; `findImports` is a project helper, not a built-in Vitest API. Real tooling may use dependency-cruiser, Madge, ESLint, ArchUnit, or the build system's module boundary checks.

Another rule can forbid Order from importing Inventory's `internal` directory:

~~~ts
const forbiddenPatterns = [
  {
    from: "modules/order/**",
    to: "modules/inventory/internal/**"
  }
];
~~~

Rules should be verified with an intentional violation fixture to prove they actually catch wrong dependencies. Also provide valid fixtures to prevent overly broad rules from blocking public contracts.

## 9. Do Not Let Public Contracts Become a Bypass

If you only ban importing `internal` directories, teams may move internal entities into public folders and continue leaking implementations.

A responsible contract must:
- Be designed around capabilities or consumer needs.
- Have stable data types and semantics.
- Avoid exposing repositories, ORM entities, SDK clients, or mutable state.
- Have an owner responsible for compatibility.
- Have consumer/provider tests.
- Avoid granting arbitrary write access to owner data.

For instance, do not rename `InventoryRepository` to `InventoryPublicRepository` and export full CRUD. Expose business operations:

~~~ts
interface InventoryPort {
  reserve(command: ReserveItemsCommand): Promise<ReserveResult>;
  getAvailability(query: AvailabilityQuery): Promise<Availability>;
}
~~~

The contract keeps inventory decisions inside Inventory. Consumers request capabilities rather than controlling how the owner implements them.

## 10. Fixing Violations by Replacing Dependencies

When resolving a violation, fix the root cause rather than merely moving imports around.

For example, Order is accessing Inventory's repository. Migration steps might be:

1. Identify which data or behavior the consumer actually needs.
2. Identify the owner and invariants Inventory must protect.
3. Design a port or API matching consumer needs.
4. Write an adapter in the appropriate layer to call the owner.
5. Switch the consumer to the new contract.
6. Add contract tests and verify critical behaviors.
7. Remove the old direct access path.
8. Update the baseline and monitor remaining consumers.

Do not create an interface that simply renames the repository while preserving direct table access. The new contract must protect ownership and reduce consumer knowledge of the implementation.

For violations where domain imports an SDK, move SDK types and mapping into an infrastructure adapter, define an application-controlled port, and inject the implementation at the composition root.

## 11. Addressing Architectural Debt by Area

A large codebase may have many groups of violations. Dividing work by area helps control scope and measure progress.

Ways to divide:
- By module owner: each team fixes the area it owns.
- By violation type: direct database access, forbidden imports, dependency cycles, leaked SDK types.
- By business flow: checkout, onboarding, billing, or reporting.
- By risk level: critical first, low-risk later.
- By touchpoint: fix violations only when modifying a related file or module.

You can apply a controlled **boy scout rule**: when editing an area, introduce no new violations and, if scope allows, remove one existing violation. However, avoid turning every pull request into an unbounded refactoring wave. Each change needs clear goals and review boundaries.

A good backlog tracks:
- Violation and location.
- Impact and priority.
- Owner.
- Remediation approach.
- Estimates or migration dependencies.
- Definition of done.
- Status and review date.

## 12. Preventing Dependency Cycles and Propagating Dependencies

A violation can create a dependency cycle:

~~~text
Order ---> Inventory
  ^           |
  |           v
  +-------- Pricing
~~~

Cycles make changes in one module ripple across others, complicating builds, tests, and deployments. If a dependency cycle appears, do not simply add an exemption rule. Find which shared contract or decision is misplaced.

Ways to resolve:
- Move abstractions toward the appropriate consumer or owner.
- Emit events when consumers only need to know an occurrence happened.
- Separate query models from write models.
- Place orchestration in an accountable application layer.
- Move small shared concepts into a common module with clear ownership, if genuinely stable.
- Eliminate reverse dependencies by passing data via ports or callbacks.

Do not create a giant `Shared` module to break cycles. If every module depends on a shared package holding frequently changing entities and services, coupling has simply relocated elsewhere.

## 13. Controlling Cross-Module Data Access

One of the highest-impact violations is multiple modules writing to the same source of truth. Rules must clearly define write authority.

Examples:
- Inventory owns quantity, reservations, and allocations.
- Order owns order status and confirmation decisions.
- Payment owns transaction status and refunds.
- Reporting may own separate read models updated via events.

Consumers can be allowed to read published projections if contracts specify freshness, version, and limits. Source write authority, however, stays with the owner.

Controls can be implemented using:
- Per-service or per-schema database credentials.
- Views/read replicas for read needs.
- Repositories confined solely to the owner's package.
- Architecture tests forbidding imports of another module's data access layer.
- Audit logs or query monitoring to detect cross-boundary access.
- Phased migrations to move legacy write paths.

Even if multiple modules share one physical database, ownership can still be protected via schemas, permissions, and code boundaries. Splitting physical databases is not the only way to achieve clear ownership.

## 14. Measuring Progress and Boundary Quality

Decreasing violation counts is a useful metric, yet not enough. A team can reduce forbidden imports by moving code into an intermediary package without reducing real coupling.

Track multiple signals:

| Metric | What It Reflects |
|---|---|
| Total violations by rule | Size of architectural debt |
| New violations per week/sprint | Ability to stop regression |
| Resolved violations | Debt paydown velocity |
| Active/overdue exceptions | Reliance on exemptions |
| Number of dependency cycles | Degree of circular dependency |
| Consumers depending on internal APIs | Degree of implementation leakage |
| Modules writing data outside owner | Ownership risk |
| Coordinated deploys required | Impact of coupling on releases |
| Lead time for contract changes | Ability to change independently |

Keep metric definitions stable across measurements. If rule sets change, record the rule version and explain shifts to avoid misleading comparisons.

Combine static numbers with real change reviews: when a module alters a schema or SDK, how many consumers must edit code? That is direct evidence of blast radius.

## 15. Roles and Responsibilities

Managing violations should not become ownerless work.

| Role | Responsibility |
|---|---|
| Module owner | Approves contracts, resolves module violations, and reviews exceptions |
| Architecture owner | Maintains rules, baselines, and resolves boundary disputes |
| Developer | Introduces no new rule-breaking dependencies, adds tests, and updates backlog |
| CI/platform owner | Maintains tooling, rule execution, and reporting |
| Reviewer | Checks new dependencies, semantics, and exception scope |
| Product/domain owner | Confirms business impact when changing ownership or workflows |

In small teams, one person may wear multiple hats. What matters is that every violation and exception has an accountable person.

Do not treat architecture gates as punishment. If rules repeatedly block valid changes, either the rule is wrong, the contract is unclear, or the exception process is too slow. Use developer feedback as a signal to refine rules while keeping boundary protection intact.

## 16. When to Block Immediately vs. Handle on a Roadmap

Not every violation requires the same policy.

Block immediately when:
- A new change creates a dependency on a private implementation.
- A new module writes directly to data owned by another module.
- Domain/application imports a forbidden SDK or framework.
- A new dependency cycle appears.
- A change exposes secrets, mutable internal entities, or inappropriate permissions in a public contract.

Manage on a roadmap when:
- The violation already exists in legacy code and is not expanding.
- Migration requires coordinating multiple consumers or data migration.
- Legacy code lacks a replacement adapter yet.
- Changing everything at once carries operational risk.
- An external dependency cannot be replaced immediately, yet has compensating controls.

In both cases, record the decision and scope. "Legacy" is not sufficient reason for permanent exemption; it only explains why a migration plan is needed.

## 17. Comprehensive Example: From Baseline to Ratchet

Suppose architecture tests detect 40 imports from Order to Inventory internals. The team cannot fix all of them right away.

**Step 1: Create the baseline.** Record all 40 locations with rule IDs and owners.

**Step 2: Enable the ratchet.** CI permits known locations but rejects any new imports.

**Step 3: Triage.** 5 locations performing direct data writes are marked critical; 20 reading internal entities are marked high; 15 using legacy helper types are scheduled later.

**Step 4: Design contracts.** Inventory publishes `ReserveItems` and `AvailabilityQuery`, along with ORM-free DTOs.

**Step 5: Migrate by consumer.** Each use-case group switches to ports, adds contract tests, and deletes old imports.

**Step 6: Update baseline.** Each time an import is removed, that exact entry is deleted from the baseline. If violations increase, CI fails.

**Step 7: Close exceptions.** Remaining locations have owners and review dates. Once migration conditions are met, delete exceptions and remove old dependencies.

The desired outcome is not just shrinking 40 down to 0. Order no longer knows Inventory's table layout or internal allocation rules; Inventory can swap implementations behind its contract without forcing Order to change.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Enabling all rules in fail mode immediately on legacy codebases | Halts all work or triggers hasty exemptions | Create a baseline and ratchet |
| Storing only total violation counts | Cannot trace locations or distinguish new violations | Store IDs, source, target, and rule |
| Auto-adding every new violation to the baseline | CI stays green while debt grows | Update baseline only when removals are verified or decisions approved |
| Exceptions without owners or expiration dates | Exemptions become permanent | Mandate owner, scope, and review date |
| Banning imports while letting entities leak via public APIs | Violations merely move elsewhere | Inspect contract semantics and ownership |
| Creating a Shared module to break all cycles | Coupling centralizes into the shared package | Place abstractions by owner and capability |
| Counting imports alone | Ignores write authority or business impact | Combine dependency graphs, data ownership, and release evidence |
| Overly broad refactoring in a single pull request | Hard to review, regression risk | Split by area and definition of done |
| Relying solely on manual code reviews | Rules get missed or applied inconsistently | Automate checkable rules |
| Treating CI gates as the goal instead of protecting contracts | Wrong rules block work and erode trust | Measure false positives, review, and refine rules |
| Failing to check new dependencies in new modules | Architectural debt keeps climbing | Start new modules with a zero-violation policy |

## 19. Process for Managing Existing Violations and Preventing New Ones

An operational workflow may include:

1. **Publish rules:** describe boundaries, ownership, and dependency direction in testable form.
2. **Scan the codebase:** run static analysis or architecture tests on the main branch.
3. **Create baseline:** store each violation with ID, rule, source, target, and owner.
4. **Triage risks:** prioritize violations affecting data, invariants, security, and releasability.
5. **Enable ratchet:** CI blocks new violations while keeping legacy violations controlled.
6. **Build backlog:** attach fix approach, owner, timeline, and definition of done.
7. **Fix by area:** replace direct dependencies with suitable contracts, adapters, or events.
8. **Manage exceptions:** narrow scope, record rationale and review date.
9. **Update baseline:** remove entries only when verified to have zero violations.
10. **Measure and review:** track trends, false positives, overdue exceptions, and impact on real changes.

This process should fit into normal development cadence. You do not need to wait for a massive refactoring project before preventing new violations.

## 20. Review Checklist

When reviewing a change or architectural policy, ask:

- [ ] Are boundaries and dependency direction described concretely enough?
- [ ] Do violations have IDs and locations for traceability?
- [ ] Does the baseline reflect current state and rule-set version?
- [ ] Does CI block new violations without forcing immediate fixes for all legacy debt?
- [ ] Do new modules enforce a zero-violation policy from the start?
- [ ] Do exceptions have narrow scope, owners, reasons, and review dates?
- [ ] Do fixes replace wrong dependencies with proper contracts?
- [ ] Do public contracts avoid exposing internal entities, repositories, and SDK types?
- [ ] Does data write authority stay with the owner?
- [ ] Are dependency cycles and circular access paths detected?
- [ ] Does the baseline shrink only when violations are genuinely eliminated?
- [ ] Are both violation counts and impacts on changes, deploys, and consumers measured?
- [ ] Is there a process to review false positives and refine rules?

## Conclusion

Managing existing violations starts with clear rules, traceable baselines, and impact-based prioritization. A ratchet stops new violations while teams pay down legacy debt area by area. Exceptions are useful only when narrowly scoped, owned, justified, and time-bound. When fixing, replace invalid dependency paths with owner-controlled contracts, while checking imports, data write authority, and public API semantics. CI, architecture tests, and code reviews work together to protect boundaries continuously. Success is measured by shrinking blast radius during changes and increasing independent releasability, not merely a low violation count.
