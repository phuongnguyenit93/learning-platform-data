# Maintaining Boundary Rules and Adapting to New Evidence

Boundary rules help a system uphold agreed ownership and dependency directions. For example, the Checkout module calls only Customer's public API; domain code does not import database adapters; only Order Service writes order data; consumers communicate via versioned contracts. Yet architectural rules only help when maintained alongside the real system.

If rules live solely in documentation, new code can route around boundaries. If rules are enforced rigidly without examining new evidence, they can block legitimate business changes or preserve boundaries that no longer fit. Architecture must be managed as a set of verifiable decisions with owners, controlled exceptions, and review mechanisms.

This lesson explains how to turn boundary rules into automated checks, track compliance and drift, evaluate exceptions, gather evidence from pull requests, dependency graphs, production telemetry, and incidents, and adapt rules while preserving clear decision history. The goal is preserving valuable boundaries and adjusting them when evidence shows the current model no longer serves responsibilities, maintainability, or operations well.

## 1. What Are Boundary Rules and What Do They Protect?

### 1.1. Rules Should Describe Permitted Relationships

A boundary rule defines which component is allowed to know, call, import, read, or write which component. Good rules specify verifiable relationships.

Examples:

- Domain does not depend on HTTP frameworks, ORMs, or vendor SDKs.
- Checkout uses only Customer's public API.
- Only Order Service writes to the Order database.
- Contract packages do not import implementation adapters.
- Consumers do not directly read internal producer tables.
- Modules do not form dependency cycles with other modules.
- Event consumers process messages according to published idempotency semantics.

Rules must state scope, exceptions, and rationale. "Modules must be loosely coupled" is too vague to verify; "Checkout must not import Customer internal packages" can be verified via architecture tests or lint rules.

### 1.2. Boundaries Have Multiple Dimensions

| Boundary dimension | What to control | Example rule |
|---|---|---|
| Source/code | Imports, package references, dependency directions | Domain does not import infrastructure |
| API/contract | Schemas, endpoints, message semantics | Consumers use only versioned public contracts |
| Data ownership | Read/write rights and invariants | Only the Order owner writes the Order aggregate |
| Runtime | Calls, timeouts, failure isolation | Optional dependencies never block core capabilities |
| Deployment | Versions and release dependencies | Independent packages do not force unrelated consumer upgrades |
| Team/ownership | Review and change accountability | Every public contract has an owner and deprecation process |

Do not rely on a single tool to inspect every dimension. Static analysis detects imports; database permissions and query audits verify write rights; tracing reveals runtime calls; release history exposes coordination.

### 1.3. Distinguish Boundary Rules from Implementation Details

A rule should protect architecture or critical commitments, not freeze coding style unnecessarily.

For example, requiring "the module must use a class named `CustomerClient`" is an implementation detail. A more meaningful rule is "Checkout depends only on the public Customer contract and does not import the Customer persistence model."

When the implementation changes from a REST client to a generated client or message projection, the boundary still holds.

### 1.4. Boundaries Must Have Owners

Every critical boundary needs clear accountability:

- Owner of the module or capability.
- Owner of the public API/event schema.
- Owner of data and write permissions.
- Owner of architecture rules and verification tooling.
- Approver authorized to grant exceptions.

Without owners, violations get passed back and forth between teams and rules gradually lose force.

## 2. Writing Rules So They Can Be Verified

### 2.1. Use a Clear Rule Structure

A boundary rule can be specified with these fields:

| Field | Question |
|---|---|
| Rule ID | Which identifier references this rule? |
| Scope | Which modules/packages/services does it cover? |
| Constraint | Which relationships are allowed or forbidden? |
| Rationale | What does the rule protect? |
| Enforcement | Which tool or process verifies it? |
| Owner | Who maintains it and handles violations? |
| Exception policy | When can exemptions be granted and for how long? |
| Review trigger | What evidence requires revisiting the rule? |

Example:

~~~yaml
id: ARCH-ORDER-001
scope: services/checkout/**
constraint:
  forbiddenImports:
    - services/order/src/persistence/**
  allowedDependencies:
    - packages/order-contracts/**
rationale: Checkout uses Order public contract and does not own Order persistence.
enforcement: architecture-test
owner: order-platform
exception:
  requires: owner-approval
  expires: required
reviewWhen:
  - order-contract changes
  - repeated consumer migration failures
~~~

This structure is illustrative; repositories may use YAML, code, ADRs, or another policy engine. What matters is having scope, rationale, owner, and verification means.

### 2.2. Avoid Vague Rules

Statements like "avoid tight coupling," "use abstractions," or "modules must be independent" specify no pass/fail criteria.

Convert them into observable conditions:

- No imports from `internal` paths.
- No edges from `domain` packages to `adapter` packages.
- No dependency cycles between bounded contexts.
- Only one service principal holds write rights to the owner schema.
- Breaking API changes require contract verification and a migration plan.
- Exceptions must have an owner and expiration date.

Qualitative principles can remain in docs, while CI and reviews need rules concrete enough for consistent enforcement.

### 2.3. Distinguish Must, Should, and Guidance

Not every guideline warrants breaking builds:

- `Must`: critical architectural or security invariant; violations block merge/release.
- `Should`: default guideline; exceptions permitted with justification and review.
- `Guidance`: advice for better design; used for discussion without automated blocking.

For instance, forbidding domain imports of database adapters can be `must`. Limiting collaborator count on a class can be `should`, since an orchestrator may legitimately coordinate multiple ports. Naming adapters by capability can be `guidance`.

If every suggestion is a hard rule, teams look for workarounds or pile up meaningless exemptions.

## 3. Turning Boundary Rules into Architecture Fitness Functions

### 3.1. Fitness Functions Are Repeatable Checks

An architecture fitness function is an automated or semi-automated check confirming an architectural property still holds as code evolves. It can run in CI, release pipelines, or scheduled audits.

Examples:

- No dependency cycles across modules.
- Domain does not import infrastructure.
- Packages consume only another module's public exports.
- API schemas introduce no unversioned breaking changes.
- A service holds no write permissions on another service's database.
- Dependency graphs pull no vendor SDKs into domain packages.

Fitness functions do not prove an entire architecture is sound. They protect specific, defined properties.

### 3.2. Example: Checking Dependency Direction

~~~text
Rule:
  domain/**
  MUST NOT depend on:
    application/infrastructure/**
    adapters/**
    web-framework/**
    vendor-sdk/**
~~~

An architecture test analyzes the import graph to flag forbidden edges. When a violation appears in a pull request, CI reports the source file, target dependency, and violated rule.

In TypeScript, you can combine ESLint restricted imports, dependency-cruiser, Nx module boundaries, or custom graph tests. In Java, use ArchUnit; in .NET, use suitable architecture tests. Tools depend on the stack, whereas rules should stay independent of tool names.

### 3.3. Example: Checking Public API Boundaries

A module can split code into public and internal areas:

~~~text
customer/
  src/
    public/
      CustomerReader.ts
      CustomerSummary.ts
    internal/
      CustomerEntity.ts
      CustomerRepositorySql.ts
      CustomerMapper.ts
    index.ts
~~~

Consumers must import only from the public entry point:

~~~ts
import { CustomerReader } from "@company/customer";
~~~

Forbidden import:

~~~ts
import { CustomerEntity } from "@company/customer/src/internal/CustomerEntity";
~~~

Lint rules or package export maps block internal path imports. However, check generated code, path aliases, and test setups so no unintended bypasses exist.

### 3.4. Example: Checking Dependency Cycles

~~~mermaid
flowchart LR
    CHECKOUT[Checkout] --> ORDER[Order]
    ORDER --> INVENTORY[Inventory]
    INVENTORY -. forbidden reverse edge .-> CHECKOUT
~~~

If Inventory needs to notify Checkout that a reservation changed, use an appropriate contract/event or application orchestration. Never add a reverse direct import just to reach a helper.

Not all cycles carry equal severity. Define scope: class, package, module, or service level. Still, any cycle coupling builds, tests, ownership, or deployments should be resolved.

### 3.5. Checking Data Ownership

Source dependency tests miss multiple services writing to one database. Supplement with:

- Per-service database roles/permissions.
- Schema ownership.
- Query audits or connection identities.
- Migration owners and reviews.
- Checks ensuring consumers do not query internal tables.
- Alerts when access outside the owner appears.

Data ownership rules should be enforced in both design and infrastructure wherever possible.

## 4. Integrating Rules into the Development Workflow

### 4.1. Check Early in Pull Requests

~~~mermaid
flowchart TD
    PR[Pull request] --> LINT[Lint and import rules]
    LINT --> GRAPH[Dependency graph checks]
    GRAPH --> CONTRACT[Contract compatibility]
    CONTRACT --> TEST[Unit and integration tests]
    TEST --> REVIEW[Owner review]
    REVIEW --> MERGE[Merge]
~~~

Fast checks should run early so developers get feedback before waiting on long suites. Contract and integration tests can scope to affected dependencies, provided public boundary changes trigger proper consumer/provider verification.

### 4.2. Distinguish Merge-Blocking Errors from Warnings

Block merges on violations of:

- Security or data-write ownership boundaries.
- Core dependency directions.
- Unapproved breaking contract changes without versioning/migration.
- Forbidden dependency cycles.
- Protected private API imports.

Warn or create tasks when:

- A module adds dependencies that appear reasonable.
- A class accumulates many collaborators needing review.
- A package shows growth in transitive dependencies.
- An exception is nearing expiration.
- A metric shifts without conclusive evidence yet.

Do not set arbitrary numeric thresholds without baselines and context. Efferent coupling rising from 4 to 6 is not automatically wrong; examine whether those dependencies serve one cohesive use case.

### 4.3. Owner Reviews Must Focus on Semantics

CI confirms valid imports but cannot tell whether a contract fits business needs. Owner reviews should examine:

- Which capability owns the data and rules?
- Does the consumer need the entire API or only a slice?
- Are implementation details leaking?
- Does the contract preserve backward compatibility?
- How are errors and timeouts represented?
- Does the change add coordination or runtime dependencies?

Automation guards verifiable structure; reviews judge semantic fit.

## 5. Managing Exceptions Without Eroding Rules

### 5.1. Exceptions Can Be Necessary

Sometimes a service must access data directly during a short-term migration, a module must import a legacy package mid-transition, or a temporary adapter must call an old API.

Exceptions can be justified when:

- There is a concrete technical or business reason.
- Scope is tightly bounded.
- An owner is accountable.
- An expiration date or exit condition exists.
- Risks are mitigated.
- A removal or target-boundary migration plan exists.

Exceptions must never become permanent ways to bypass rules.

### 5.2. Record Exceptions Explicitly

~~~yaml
ruleId: ARCH-CUSTOMER-002
requester: checkout-team
ownerApproval: customer-platform
scope:
  - services/checkout/src/migration/**
reason: Temporary dual-read during customer schema migration.
risk: Checkout temporarily knows the legacy response shape.
mitigation:
  - Add compatibility test for both schema versions.
  - Emit metric for legacy path usage.
expiresOn: 2027-03-31
exitCondition: All supported customer records use the new contract.
~~~

This is an illustrative example. Use your organization's real decision/exception tracker if available. Never record secrets or sensitive data in exception records.

### 5.3. Set Expirations and Review Reminders

An exception without expiration easily becomes a permanent dependency. Use:

- Calendar expiration dates.
- Release milestones.
- Percentage of migrated consumers.
- Removal of legacy APIs.
- Completion of data migrations.

If exit criteria are unmet at expiry, the owner must renew with fresh justification and residual risk assessment. Never auto-renew simply because the deadline passed.

### 5.4. Do Not Turn Exceptions into a Parallel Architecture

If multiple consumers request the same exception, that signals the current boundary rule or public API is ill-fitted. Revisit the shared design instead of approving endless exemptions.

## 6. Gathering New Evidence from Multiple Sources

### 6.1. Evidence from Code Changes

Track:

- Do pull requests routinely touch many modules?
- Do implementation edits force consumers to change code?
- Are new internal-path imports appearing?
- Are unusual dependency cycles or transitive dependencies emerging?
- Which tests break repeatedly purely from internal structure changes?

Use code ownership, import graphs, and commit history to spot trends. One large PR may reflect a legitimate cross-module feature; classify before labeling it coupling.

### 6.2. Evidence from Releases and Deployments

Track:

- Share of releases requiring synchronized deployment.
- Consumers forced to bump versions for unrelated changes.
- Wait times for other owners' reviews or releases.
- Frequency of multi-service rollbacks.
- Breaking changes and consumer migration times.
- Frequency of compatibility exceptions.

If packages are separated yet every team still deploys together due to pipelines or versioning policies, technical boundaries may have improved without achieving release autonomy.

### 6.3. Evidence from Runtime and Production

Use traces, metrics, and logs to check:

- Which services call which services in real traffic.
- Which dependencies drive latency or timeouts.
- Whether failures cascade across capabilities.
- Whether fallbacks trigger and behave safely.
- Whether consumers actually use retained API/event fields.
- Whether data queries cross ownership lines.

Runtime evidence uncovers dynamic dependencies invisible to static graphs, such as plugins, reflection, brokers, or shared databases.

### 6.4. Evidence from Incidents and Support

Incidents can expose misplaced boundaries:

- One schema migration brings down multiple services.
- One slow service stalls all of checkout.
- A consumer writes invalid data into an owner's table.
- An API changes semantics without contract tests catching it.
- Rollbacks cannot execute independently.
- Teams do not know who owns restoring a capability.

After an incident, do not stop at adding retries or dashboards. Investigate whether ownership, contracts, or dependency directions contributed.

### 6.5. Evidence from Developers

Developer feedback uncovers friction invisible in telemetry:

- Difficulty testing modules independently.
- Inability to understand flows without asking other teams.
- Having to read internal implementations of dependencies.
- Every change needing multiple reviewers.
- Local development requiring too many running services.
- An abstraction carrying too many flags to serve divergent consumers.

Qualitative feedback must be cross-checked against concrete examples and trends. Do not reshape architecture on a single anecdote.

## 7. Evaluating Evidence Before Updating Rules

### 7.1. Distinguish Symptoms from Root Causes

For instance, rising multi-module pull requests can stem from:

- A genuinely cross-cutting new feature.
- Shared models leaking internal representations.
- Public contracts missing required fields.
- Package release coupling.
- Unclear ownership.
- Team splits misaligned with workflows.

Do not reflexively add more abstractions. Identify which dependency creates the cost and why.

### 7.2. Assess Evidence Reliability

| Evidence | Typical reliability | Limitations |
|---|---|---|
| Import graph | High for static dependencies | Misses runtime-only dependencies |
| Deployment history | High for actual releases | Does not explain causes of coordination |
| Distributed traces | High for observed requests | May miss rare flows or peak loads |
| Incident reports | High for failures that occurred | Can bias toward dramatic outages |
| Developer surveys | Useful for surfacing friction | Subjective, needs verification |
| Single large PR | Low in isolation | May be a valid cross-module feature |
| Dependency counts | Useful for trends | Does not measure semantics/cohesion |

Strong evidence comes from multiple independent sources pointing to the same issue.

### 7.3. Ask Falsifying Questions

Before changing a rule, challenge your hypothesis:

- If this import is banned, does an adequate public API exist to replace it?
- If packages split, are owners and pipelines truly independent?
- If moving to events, who handles retries, duplicates, and ordering?
- If removing shared database access, will consumers get fresh-enough data?
- If capping fan-out, does it break a mandatory business step?

A sound decision explains both its benefits and the conditions under which it fails.

## 8. Process for Adapting Boundary Rules

### 8.1. A Controlled Adaptation Loop

~~~mermaid
flowchart TD
    OBSERVE[Observe code, release and runtime evidence] --> HYPOTHESIS[Form a boundary hypothesis]
    HYPOTHESIS --> REVIEW[Review with owners and consumers]
    REVIEW --> DECISION[Record decision and trade-offs]
    DECISION --> UPDATE[Update rule and enforcement]
    UPDATE --> MIGRATE[Apply changes incrementally]
    MIGRATE --> VERIFY[Verify tests and production signals]
    VERIFY --> OBSERVE
~~~

Follow this sequence:

1. **Observe:** collect evidence from code, releases, runtime, incidents, and developer feedback.
2. **Hypothesize:** identify which boundary or rule creates cost or risk.
3. **Verify scope:** locate affected consumers, owners, and contracts.
4. **Propose change:** describe the updated rule, exceptions, and impacts.
5. **Review:** involve producer, consumer, and platform/security owners as needed.
6. **Record decision:** capture rationale, alternatives, and consequences.
7. **Update enforcement:** update architecture tests, lint rules, permissions, or pipelines.
8. **Migrate:** transition consumers in phases while keeping compatibility.
9. **Re-measure:** compare the same evidence types before and after.
10. **Retain or refine:** a rule takes full effect only once enforcement and ownership are updated.

### 8.2. Plan Rule and Code Changes Together

If docs say consumers cannot import internal APIs yet CI does not check, the rule is merely advice. If CI blocks imports before a public API replacement exists, developers get blocked with no path forward.

Every boundary change needs:

- Rule/documentation updates.
- Required public APIs or adapters.
- A migration plan.
- Architecture/contract tests.
- An exception policy.
- Owners and effective dates.

### 8.3. Use Phased Rollouts for Legacy Dependencies

You can:

- Start in report-only mode to measure existing violations.
- Classify violations and assign owners.
- Block new violations first rather than breaking all legacy code.
- Build replacement public APIs/adapters.
- Migrate consumers in batches.
- Enable strict enforcement once migration paths are ready.
- Remove exceptions after migration finishes.

Never leave report-only mode on indefinitely. Set a review date to either enforce or drop an ill-fitting rule.

## 9. Recording Architectural Decisions and Change History

### 9.1. Use Architecture Decision Records (ADRs)

An ADR can capture:

- Context: situation and evidence.
- Decision: chosen rule or boundary.
- Alternatives: options considered.
- Consequences: benefits, costs, and risks.
- Enforcement: protecting tests/pipelines.
- Owners: accountable parties.
- Review trigger: when to revisit.

Example:

~~~text
ADR-024: Checkout uses Customer public contract

Context:
  Checkout imports Customer persistence types.
  Customer schema migrations repeatedly require Checkout changes.

Decision:
  Checkout may depend on Customer public contract only.
  Customer persistence remains private to Customer service.

Alternatives:
  Keep shared entity.
  Introduce a shared database view.

Consequences:
  Add an adapter and contract tests.
  Consumer migration can proceed incrementally.

Review trigger:
  Revisit if the public contract cannot meet checkout's freshness
  or latency requirements.
~~~

ADRs are not rubber stamps for finished choices. They help future maintainers understand why rules exist and what conditions justify changing them.

### 9.2. Record Superseding Decisions Instead of Deleting History

When a new rule replaces an old rule:

- Mark the old rule/ADR as `superseded`.
- Link to the new decision.
- Record the effective date.
- Note remaining migrations or exceptions.
- Update tests and owners.

History separates a deliberately revised rule from a forgotten one.

### 9.3. Prevent Contradictions Between Docs and CI

If an ADR states one rule while lint/architecture tests enforce another, developers lose trust in governance.

Each rule should have one authoritative reference. When updating rules, update documentation and enforcement in the same change set or linked rollout plan.

## 10. Adapting Rules When New Evidence Arrives

### 10.1. When to Relax a Rule

A rule may be relaxed when:

- It blocks a valid capability with clear ownership.
- A dependency is verified stable and public.
- Adapter costs exceed coupling risks within a bounded scope.
- Runtime evidence proves a synchronous call with a strict deadline is needed.
- Repeated exceptions show the rule is overly broad.

Relaxations require scope and rationale. Allowing one adapter to import a specific SDK does not allow the whole domain to import it.

### 10.2. When to Tighten a Rule

A rule may be tightened when:

- Consumers begin importing internal paths.
- Multiple services write outside their data ownership.
- Breaking contracts cause incidents.
- Dependency cycles emerge.
- Shared packages pull in unneeded transitive dependencies.
- Downstream failures cascade into unrelated capabilities.
- Legacy exceptions persist without valid reasons.

Tightened rules need migration paths and effective dates. Avoid hard-blocking legacy code abruptly without replacement paths.

### 10.3. When to Change Boundaries Instead of Thresholds

If a module repeatedly violates dependency limits because it owns unrelated capabilities, raising the limit hides the issue. Revisit module boundaries and responsibilities.

If multiple consumers need the same contract yet the current package drags in unrelated implementations, extract a contract package instead of granting import exemptions.

If one service routinely needs another service's data, ownership or bounded context placement may be wrong; adding another API may not fix it.

### 10.4. Do Not Change Rules from a Single Incident Without Analysis

An incident is a vital signal, yet verify:

- Was the failure a boundary violation or an implementation bug?
- Was it an anomalous dependency or a one-off misconfiguration?
- Would the current rule have prevented it?
- Would tightening the rule impose heavy costs on valid use cases?
- Could tests, observability, or runtime guards solve it without moving boundaries?

After a severe incident, apply immediate short-term mitigations if needed, but base permanent architectural changes on analysis.

## 11. Monitoring Boundary Rule Health

### 11.1. Compliance Indicators

| Indicator | Interpretation |
|---|---|
| New boundary violations | New violations caught in pull requests |
| Existing violations | Remaining architectural debt |
| Exception count | Active exemptions |
| Expired exceptions | Overdue exemptions |
| Public API usage | Consumers properly using public APIs |
| Forbidden import count | Imports into internal/forbidden packages |
| Dependency cycle count | Cycles at the analyzed level |
| Unauthorized data access | Reads/writes outside data ownership |

Do not optimize blindly to zero if doing so drives workarounds. Track trends, severity, and remediation times.

### 11.2. Change-Impact Indicators

- Modules edited per implementation change.
- Consumers affected by breaking contracts.
- Share of releases needing multi-team coordination.
- Wait times for owner reviews.
- Services impacted per incident.
- Capability recovery time after downstream failures.
- Share of rollbacks executable independently.

This evidence confirms whether boundary rules deliver real benefits or merely add checks.

### 11.3. Runtime and Reliability Indicators

- Dependency p95/p99 latency.
- Timeout and retry rates.
- Circuit breaker open duration.
- Consumer lag and dead-letter counts.
- Failure propagation.
- Fallback activation and correctness.
- Error rates per capability.

Runtime metrics show whether boundaries isolate faults effectively. Do not use service count or request count as a sole proxy for coupling.

### 11.4. Test Quality Indicators

- Share of public contracts with contract tests.
- Adapters with appropriate integration tests.
- Architecture rules active in CI.
- Time to detect boundary regressions.
- Flaky or whole-system-dependent tests.
- Production defects caused by incompatibility.

High coverage does not prove sound boundaries. Prioritize testing semantics and boundary risks.

## 12. Example: Adapting a Rule After New Evidence

### 12.1. Initial Rule

~~~text
ARCH-HTTP-001:
  Domain and application modules must not call remote services directly.
  All outbound calls go through an adapter.
~~~

The intent was keeping HTTP clients and vendor SDKs out of domain and application modules.

### 12.2. New Evidence

Months later, a team had a use case calling an internal identity service to verify tokens. Tracing showed the call occurred at the application boundary, carried a short timeout, used a stable contract, and required a synchronous result before proceeding.

The team proposed dropping the rule across all of application. Yet the evidence supported only one specific capability, not unrestricted outbound HTTP calls everywhere.

### 12.3. Scoped Adjustment

Updated rule:

~~~text
ARCH-HTTP-001:
  Domain must not depend on transport clients.
  Application may depend on an application-owned port.
  Only the approved identity adapter may use the identity HTTP client.
  The adapter must enforce the configured deadline and map errors.
~~~

Additions:

- The identity port is owned by the application boundary.
- The adapter has integration/contract tests.
- Timeout and error mapping are tested.
- Other outbound calls follow the original rule.
- The exception carries an owner and review trigger.

This is an evidence-based adjustment, not abandoning dependency inversion.

### 12.4. Post-Adjustment Verification

After updating the rule:

- Architecture tests confirm domain imports no HTTP clients.
- Only the identity adapter imports that specific client.
- Contract tests verify request/response shapes.
- Tracing confirms deadlines and failure rates.
- Scheduled review later evaluates whether the exception remains necessary.

If the identity provider later changes, the port remains unchanged and only the adapter updates.

## 13. Periodic Review Cadence

A review cadence may include:

1. **Weekly or per sprint:** inspect new violations and expiring exceptions.
2. **Per release:** check breaking contracts, dependency graphs, and compatibility.
3. **Post-incident:** assess whether boundaries widened or contained blast radius.
4. **Quarterly or on major changes:** re-evaluate ownership, module boundaries, and fitness functions.
5. **Post-migration:** retire old exceptions, rules, and compatibility paths.

Frequency should match system scale. A small module can handle reviews during normal code reviews; a multi-service platform may need architecture owners and dedicated dashboards.

Every review should conclude with one of these decisions:

- Keep the rule as evidence still supports it.
- Relax the rule within a bounded scope and record an exception.
- Tighten the rule to address new risks.
- Change boundaries or ownership.
- Retire an obsolete rule.
- Gather additional evidence before deciding.

Never end a review with just a list of issues lacking owners and next actions.

## 14. Mistakes When Maintaining Boundary Rules

### 14.1. Documenting Without Enforcing

Unchecked rules drift as code evolves. Match enforcement strength to rule criticality.

### 14.2. Rigid Enforcement Without Migration Paths

A new rule can fail hundreds of legacy imports. Use report-only mode, block new violations, and migrate incrementally as needed.

### 14.3. Creating Too Many Tiny Rules

Overlapping rules confuse developers about what truly matters. Group by invariants and keep a single source of truth.

### 14.4. Setting Arbitrary Metric Thresholds

Capping dependency or changed-file counts without context breeds workarounds. Use metrics to spot review candidates, not as mechanical targets.

### 14.5. Exceptions Without Owners or Expiry

Long-lived exemptions hollow out boundaries. Specify scope, mitigations, and exit conditions.

### 14.6. Updating Rules While Forgetting CI

Drift between docs and enforcement erodes trust. Update both together and verify new rules actually execute.

### 14.7. Omitting Decision History

Recording only the latest state hides why rules changed. Use ADRs/superseding links to preserve rationale and trade-offs.

### 14.8. Looking Only at Source Graphs

Source graphs miss runtime behavior, data access, and release coordination. Combine multiple evidence sources.

### 14.9. Never Re-Evaluating Benefits After Enforcement

A rule might cut imports while increasing coordination or making tests harder. Measure real impact and stay ready to adjust.

## 15. Checklist for Maintaining and Adapting Rules

- [ ] Does each boundary rule have an ID, scope, rationale, and owner?
- [ ] Are constraints concrete enough to verify?
- [ ] Are must/should/guidance levels distinguished?
- [ ] Are fitness functions or suitable review processes in place?
- [ ] Do CI and documentation describe the same rule?
- [ ] Are new violations separated from legacy debt?
- [ ] Do exceptions list requester, approver, mitigation, and expiry?
- [ ] Are expiring exceptions tracked?
- [ ] Does evidence draw from code, releases, runtime, incidents, and developer feedback?
- [ ] Are symptoms distinguished from root causes?
- [ ] Were falsifying questions asked before modifying rules?
- [ ] Do ADRs record context, decision, alternatives, and consequences?
- [ ] Are superseded rules marked when replaced?
- [ ] Are migration plans and compatibility windows defined?
- [ ] Was impact measured after boundary changes?
- [ ] Are review schedules and next-action owners defined?

**Conclusion:** Boundary rules must be concrete enough to verify, flexible enough to accommodate valid changes, and transparent enough for every team to understand why they exist. Protect critical invariants with fitness functions, assign owners to rules and contracts, manage time-bounded exceptions, and adapt based on evidence from code, releases, runtime, incidents, and developer feedback. Every rule change should be accompanied by recorded decisions, enforcement, and a migration plan. A sustainable architecture is not one that never alters boundaries; it is one that can explain why boundaries exist, recognize when evidence has shifted, and adapt while preserving clear ownership and collaboration.
