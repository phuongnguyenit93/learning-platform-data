# Choosing Monorepo or Polyrepo Based on Coordination Models in Microservices

## 1. Context: Where Source Code Lives Is a Coordination Decision

In a microservices system, each service can have its own lifecycle: its own development team, testing pipeline, deployment schedule, security requirements, and data exchange contracts. As a system grows from a few services to dozens, repository organization directly impacts how teams modify APIs, update shared libraries, review changes, coordinate migrations, and release.

There are two common organizational models:

- **Monorepo:** multiple services, libraries, and contracts are stored together in a single Git repository, typically under independent directories.
- **Polyrepo (multi-repo):** services and libraries are split across multiple Git repositories; each repository has its own governance and CI/CD workflow.

Example:

```text
MONOREPO                           POLYREPO
commerce-platform/                 orders-service.git
  services/orders/                   src/
  services/payments/                 build.gradle
  services/inventory/                .github/workflows/
  contracts/
  libraries/                       payments-service.git
  tooling/                           src/
  .github/workflows/                 build.gradle

                                   inventory-service.git
                                     src/

                                   commerce-contracts.git
                                   shared-observability.git
```

**Monorepo does not mean monolith. Polyrepo does not automatically guarantee microservice independence.** A monorepo can still build, test, and deploy each service independently; a polyrepo can still become version-locked and require releasing all services together if the architecture is tightly coupled.

The right decision must stem from the **change coordination model**: who frequently needs to make changes together, who owns which parts, what access boundaries exist, how compatibility is enforced, and which changes require atomicity in source control.

### Learning Objectives

After this lesson, you will be able to:
1. Distinguish repository boundaries, code module boundaries, service boundaries, and deployment boundaries.
2. Evaluate monorepo vs. polyrepo based on team ownership, cross-service change frequency, contracts, and release independence.
3. Design CI/CD around changed paths, dependency graphs, and contract verification.
4. Explain why an atomic commit in a monorepo **does not mean** an atomic deployment.
5. Handle shared libraries, versioning, access control, cross-testing, and database/event schema changes.
6. Establish selection criteria, migration paths, and guardrails so the repository supports the real organizational model.

## 2. Four Easily Confused Boundaries

| Boundary | What It Determines | What It Does Not Automatically Determine |
| --- | --- | --- |
| **Git repository** | Commits, branches, read/write permissions, reviews, and source history | Whether services are independent at runtime |
| **Build module/package** | Internal dependencies, caching, build tasks, artifacts | Whether services must be deployed together |
| **Service/process** | APIs, data, runtime resources, failure boundaries | Whether it must live in a separate repository |
| **Deployment/release unit** | Deployable/rollbackable target, version, canary | One-to-one correspondence with Git structure |

For example, a Git repository contains `orders` and `payments` under two directories. If each service has its own container image, database, and deployment pipeline, they remain two independent microservices at runtime. Conversely, two separate Git repos that require simultaneous publishing, share an uncontrolled database schema, and depend on the same unversioned snapshot library remain tightly coupled.

Practical rule: **choose repository structure to optimize collaboration and source control; design service boundaries and deployment to preserve operational independence.** The two sets of decisions are related, not interchangeable.

## 3. Monorepo: Advantageous When Changes Need to Be Viewed as a Whole

A monorepo consolidates related components into a single Git history and a unified code discovery surface.

```text
commerce/
├── services/
│   ├── orders/
│   │   ├── src/
│   │   ├── Dockerfile
│   │   └── build.gradle
│   ├── payments/
│   │   ├── src/
│   │   ├── Dockerfile
│   │   └── build.gradle
│   └── inventory/
│       ├── src/
│       └── build.gradle
├── contracts/
│   ├── orders-openapi.yaml
│   ├── payment-events.avsc
│   └── inventory-openapi.yaml
├── libraries/
│   └── tracing/
├── tooling/
│   └── build-logic/
├── settings.gradle
└── .github/workflows/
```

### Common Benefits

**Changes can travel in a single commit/PR.** When adding a `reservationId` field to an event, teams can see the contract, publisher, consumer, and corresponding tests in the same diff. This reduces blind spots across repos when source-level coordination is needed.

**High discoverability.** Developers can find endpoint callers, serializers, and shared libraries without hunting across multiple repositories and access permissions. Lint, formatting, security, and build platform rules can be shared easily.

**Large-scale refactoring is easier to control at the source level.** Upgrading a library or changing an API allows updating multiple consumers and verifying impact within a single PR, provided the build graph is well-defined.

**Easy to establish a consistent development environment.** A unified set of tooling, wrappers, conventions, and local runtime setups reduces variance across teams.

### Costs and Risks

- Large repositories slow down cloning, indexing, and searching without proper tooling.
- A "run every test and deploy every service on every commit" pipeline causes costs to skyrocket rapidly.
- Shared branches and global rules can create friction when multiple teams want different change cadences.
- A PR modifying multiple services may blur who has approval authority and who owns rollback responsibility.
- Confidential code reading policies or legal isolation requirements are hard to enforce if every member has read access to the entire repo.
- Shared commit history does not guarantee that every service runs from the same commit in production.

**A monorepo only truly works at scale with a build graph, ownership rules, review workflows, and selective CI.** A single Git repo lacking these elements quickly becomes a bottleneck where pipelines wait on one another.

## 4. Polyrepo: Advantageous When Services Are Independent Ownership and Operational Units

In a polyrepo, each service or artifact group has its own repository.

```text
orders-service.git
  src/
  Dockerfile
  build.gradle
  .github/workflows/

payments-service.git
  src/
  Dockerfile
  build.gradle
  .github/workflows/

inventory-service.git
  src/
  Dockerfile
  build.gradle
  .github/workflows/

commerce-api-contracts.git
  orders-openapi.yaml
  payment-events.avsc
```

### Common Benefits

**Clear ownership.** The Orders team decides the release cadence, branch protection, and review rules for Orders. Critical services can have distinct policies and access controls.

**Isolated pipelines and change histories.** A commit to Orders does not automatically trigger a Payments build unless there is a corresponding dependency or contract event. Teams can control technology choices and lifecycles independently within architectural boundaries.

**Smaller read/write permission scope.** When working with vendors, partners, or sensitive source code, separate repos allow enforcing granular access boundaries.

**Stronger accountability for public APIs.** Because providers cannot arbitrarily edit consumer code at the same time, they tend to treat API/schema versions as published contracts.

### Costs and Risks

- Cross-service changes require multiple PRs, coordinated merge ordering, and coordinated releases.
- Upgrading a shared library across 40 repos may require automation and strict versioned dependencies.
- Discovering affected consumers is difficult without a dependency catalog and contract registry.
- Tooling, security checks, and pipeline templates easily drift if teams copy configurations and forget to update them.
- A coordinated change can temporarily sit in a state where "repo A is merged, repo B is not," requiring strict compatibility processes.
- Tracing and diagnosing a bug must not depend on manually piecing together revisions from individual repos.

**Polyrepo only reduces coordination overhead when service boundaries and contracts are sufficiently stable.** If every minor change requires editing four repos simultaneously, splitting repos is merely masking architectural coupling.

## 5. The Decision Axis: Team Coordination Model

Instead of starting with "which repo model is better," examine the organization's **change patterns and decision-making authority**.

| Coordination Model | Indicators | Direction to Prioritize |
| --- | --- | --- |
| Small team owning multiple services | Same people modify API and consumer; frequent cross-service changes | Monorepo can reduce coordination overhead |
| Multiple teams sharing a standardized platform | Need synchronized refactor/lint/security rollouts; changed-target build tooling available | Monorepo with clear ownership is reasonable |
| Multiple teams with independent release authority | Relatively stable contracts; low cross-service change rate | Polyrepo is often suitable |
| Services with distinct sensitive data or source code | Strict read/write access separation, audit, or contractor isolation required | Polyrepo or dedicated repository for sensitive zones |
| Dedicated platform team managing toolchains | Teams want service independence but need shared standards | Either model works; focus on templates, catalog, and policies |
| System spanning multiple languages/stacks | Builds need strong isolation and diverse toolchains | Polyrepo isolates easily; monorepo remains viable with a strong build graph |
| Teams constantly modifying the same contracts together | Lacking compatibility policies or flawed domain boundaries | Fix contracts first; repository layout alone does not cure coupling |

Do not use **service count** as the sole criterion. Five services across five different companies have vastly different permission needs than fifty services managed by one platform team with a strong build system.

### Practical Assessment Questions

1. Out of the last 20–50 PRs, how many required editing multiple services?
2. Were those cross-cutting changes genuine source refactors that belong together, or symptoms of contract coupling needing improvement?
3. Does each service have its own owner and deploy/rollback schedule?
4. Is source read access uniform, or must certain teams/partners be restricted?
5. When service A changes a contract, how does team B detect and verify compatibility?
6. When a shared library needs an urgent security patch, how long does it take all consumers to adopt the patched version?
7. What are the current CI costs, clone/build times, and flaky test rates?
8. In a typical workday, how often do developers switch repositories, sync local scripts, or open multiple PRs for one change?

Look at data on **coordination time, lead time, and cross-change frequency**, rather than deciding purely from individual Git preferences.

## 6. Atomic Commits Are Not Atomic Deployments

One advantage of a monorepo is the ability to commit changes to both producer and consumer simultaneously:

```text
Commit 7f1a:
  contracts/payment-event.avsc
  services/payments/Publisher.java
  services/orders/PaymentConsumer.java
```

However, production may currently be running:

```text
Payment Service: revision 7f1a (new)
Orders Service:  revision 4c2b (old)
Inventory:       revision a8d0 (unchanged)
```

If the new event is incompatible with the old consumer, the monorepo deployment will still fail. An atomic commit only proves that **source code changed in the same snapshot**, not that services roll out at the exact same instant. Distributed rollouts involve network delays, canaries, retries, independent rollbacks, and windows of mixed-version execution.

Therefore, every microservices system must design for:
- **Backward compatibility:** a new producer does not break existing old consumers.
- **Forward compatibility:** a new consumer can handle data from an old producer when necessary.
- **Expand/contract migrations:** add new capabilities first, migrate consumers next, remove old schemas/fields last.
- **Version-aware deployment:** know which service is running with which contract/artifact version.

A monorepo aids reviewing multi-component changes; polyrepo forces expressing multi-part changes via separate PRs/releases. Both still require runtime compatibility enforcement.

## 7. Changing APIs and Events: Coordinate via Contracts, Not Repo Location

For example, Orders consumes a `PaymentSucceeded` event with the schema:

```json
{
  "paymentId": "pay-42",
  "orderId": "order-83",
  "status": "SUCCEEDED",
  "amount": "250000.00"
}
```

The Payment team wants to rename `orderId` to `checkoutId`. Dropping the old field immediately can cause old consumers to fail.

The **expand → migrate → contract** path:

1. **Expand:** the producer adds `checkoutId` while keeping `orderId` during the transition period; define value/semantics rules.
2. **Verify:** contract tests confirm the old consumer can still read the new event and the new consumer can read the old event if required during rollout.
3. **Migrate:** Orders updates to read the new field, deploys, and observes instances/consumer groups completing the switch.
4. **Contract:** remove `orderId` only when supported consumers have migrated, historical data/events are handled per policy, and the registry permits it.
5. **Retire:** update documentation, schema compatibility checks, and end-of-support timelines.

In a monorepo, producer/consumer source edits may sit in the same PR yet still deploy sequentially through the steps above. In a polyrepo, contract versions and individual consumer PRs must be linked via issues/release plans, while provider CI verifies supported contracts.

For databases, the same principle applies: never drop a column read by an older version while the service is undergoing a rolling deploy. For gRPC/Protobuf, pay attention to field numbers and reserved fields; for event schema registries, apply appropriate compatibility modes. Never treat a field rename as an internal refactor once data crosses service boundaries.

## 8. Ownership and Reviews: Who Can Change What?

### In a Monorepo

You must define owners by path, such as GitHub CODEOWNERS:

```text
/services/orders/       @orders-team
/services/payments/     @payments-team
/services/inventory/    @inventory-team
/contracts/             @architecture-team
/tooling/               @platform-team
```

This is an example pattern; mandatory reviews also depend on branch protection and Git hosting configuration. CODEOWNERS alone does not replace Git read permissions.

Rules may include:
- A PR modifying a service requires review from its owning team.
- A PR changing a public contract requires review from the provider and affected consumer representatives.
- A PR modifying build logic or shared libraries requires platform owner approval.
- A PR modifying multiple services must state the rollout scope and compatibility guarantees.
- CI runs only affected targets, though certain cases require repository-wide checks.

Risk to manage: users with broad merge privileges can push deep changes to services they do not own if protections are misconfigured; mono-ownership must be enforced in workflow policies.

### In a Polyrepo

Each repo enforces its own owners/reviewers and branch protection. The challenge shifts to **connective responsibility**:
- Where do provider contracts live and who manages versioning?
- Are consumers notified when a provider introduces a breaking change?
- Do shared libraries have owners, release notes, and deprecation schedules?
- Which team coordinates a change requiring three PRs to be merged?
- When production fails, which team traces the actual combination of deployed releases?

Without clear answers, a polyrepo may exhibit strong local ownership while lacking ownership of **cross-service business journeys**.

## 9. Shared Libraries: Don't Let "Sharing" Become Coupling

Services often need to share tracing, authentication helpers, logging conventions, or client SDKs. However, shared libraries require clear boundaries and versioning.

**In a monorepo**, libraries can be referenced directly via the build graph:

```text
commerce/
  libraries/observability/
  services/orders/
  services/payments/
```

A change in `libraries/observability` may trigger builds/tests across all affected consumers. This enables verification at the same revision, yet can also force changes across dozens of services if dependencies are poorly managed.

**In a polyrepo**, libraries are typically published as versioned artifacts:

```text
com.example.platform:observability-starter:2.4.1
```

Each service proactively upgrades versions, requiring audits of consumers on older versions and automation to open update PRs. Avoid publishing mutable artifacts under a fixed version, as this destroys reproducibility.

Prefer sharing:
- Stable cross-cutting concerns: telemetry conventions, vetted security primitives, build conventions.
- Client SDKs or DTOs generated from **versioned contracts**.
- General-purpose utilities with clean APIs.

Be cautious when sharing:
- JPA entities, database models, and domain aggregates across multiple bounded contexts.
- "Common" modules containing rapidly changing business logic that forces every service to upgrade simultaneously.
- Mechanisms that directly access another service's database.
- Shared libraries that depend directly on internal implementation structures of multiple services.

If the Orders service must wait for Payments to release a new shared domain model just to change an internal status, the primary issue is coupling—not merely a suboptimal repo choice.

## 10. Monorepo CI/CD: Run Only Affected Targets

Common mistake:

```text
Every commit:
  build all services
  run all unit + integration + E2E tests
  build all Docker images
  deploy all services
```

With 50 services, this easily turns a single README edit into hours of CI. A monorepo requires **affected-target analysis** and reliable caching.

### Dependency Model

```text
changed files
      |
      v
map path → build target
      |
      v
reverse dependency graph
      |
      +→ orders
      +→ payments
      +→ contracts-compatibility
      |
      v
compile/test/package affected targets
      |
      v
publish immutable artifacts
      |
      v
deploy selected services only
```

Examples:

| Changed Files | Actions to Consider Running |
| --- | --- |
| `services/orders/src/**` | Orders compile, unit, component, and relevant integration tests |
| `contracts/payment-event.avsc` | Validate schema, provider/consumer contract tests, affected services |
| `libraries/observability/**` | Library tests and every service that actually depends on it |
| `tooling/build-logic/**` | Broader build checks because rules can impact the entire repo |
| `infra/gateway/**` | Gateway tests and relevant smoke/route checks |
| `docs/**` | Docs/link linting if needed; do not auto-deploy all services |

File path filters alone are insufficient when transitive dependencies exist. If library A changes and Orders depends on A, Orders must enter the affected set even if no file under `services/orders` was edited.

If change analysis cannot safely determine impact, the sensible fallback is running a broader scope; **never skip tests because the dependency graph failed**.

### Caching and Reproducibility

- Cache keyed by toolchain, dependency lockfiles, and actual inputs; prevent cross-branch cache poisoning.
- Separate build artifacts per service and tag versions by immutable Git SHA or digest.
- Never use a mutable `latest` tag to claim PR tests match the deployed image.
- Never let a single workflow deploy every service just because the repository has a new revision.
- When a shared build library changes, explicitly declare which downstream targets are rebuilt.

Some organizations use Bazel, Nx, Pants, Turborepo, or custom build orchestration. With Gradle multi-project builds, Gradle provides a project dependency graph, configuration/build caching when properly configured, and project-scoped task invocation. Any tool still requires proper affected-target policies; never treat a tool's name as a guarantee of optimal CI.

## 11. Monorepo Example Using Gradle Multi-Project

An illustrative Java/Spring Boot structure:

```text
commerce/
  settings.gradle
  build.gradle
  gradle/wrapper/
  services/
    orders/build.gradle
    payments/build.gradle
  libraries/
    tracing/build.gradle
```

`settings.gradle` can declare project paths (must match actual layout):

```groovy
rootProject.name = 'commerce'

include ':services:orders'
include ':services:payments'
include ':libraries:tracing'
```

Each service has its own build tasks:

```text
./gradlew :services:orders:test
./gradlew :services:orders:bootJar
./gradlew :services:payments:test
./gradlew :services:payments:bootJar
```

These commands illustrate project task invocation, not literal instructions for a specific repository. On Windows, `gradlew.bat` can be used where appropriate.

For example, Orders depends on the tracing library but does not depend on Payments source code:

```groovy
dependencies {
    implementation project(':libraries:tracing')
    // Orders interacts with Payments via client/protocol contracts.
}
```

If Payments deploys separately, **do not create a direct Gradle dependency on Payments' runtime module** just to reuse a few DTOs. Generate clients from OpenAPI/Protobuf or use a contract/SDK artifact with clear versioning and ownership.

In a monorepo, Gradle composite or multi-project builds help reuse build conventions, provided they avoid dependency cycles and do not force every module into a single Spring Boot process.

## 12. Polyrepo CI/CD: Artifact Versioning and Compatibility at the Center

In a polyrepo, each repo runs an independent pipeline:

```text
orders-service.git
  PR → test → build orders image → publish digest → deploy orders

payments-service.git
  PR → test → build payments image → publish digest → deploy payments

commerce-contracts.git
  PR → schema validation → compatibility verification
                             |
                             +→ notify consumers/providers requiring checks
```

Key practices:
1. **Every artifact has an immutable identity:** version, commit SHA, image digest, SBOM when required.
2. **Every contract has clear versioning/schemes:** consumers know which artifact they need; providers know which contracts remain supported.
3. **Impactful release notes:** document breaking changes, migrations, and deprecation windows.
4. **Dependency automation:** bots open PRs to update SDKs, clients, and shared libraries and trigger consumer CI checks.
5. **Cross-repo orchestration:** multi-repo changes track linked issues/plans with milestones for "provider compatible", "consumer migrated", and "old path retired".
6. **Service catalog:** maps owners, repos, runtime services, API schemas, topics, databases, and deployment environments.
7. **Compatibility gate:** never publish a breaking API merely because the producer build succeeded.

Example library publish flow:

```text
shared-security.git
   |
   +--> test security contracts
   +--> publish 2.6.0
   |
   +--> dependency bot opens PR in orders.git
   +--> dependency bot opens PR in payments.git
   |
   +--> each consumer tests, reviews, and releases independently
```

This mechanism carries coordination cost, but in return each consumer chooses when to upgrade within security and compatibility deadlines.

## 13. Contract Tests and Consumer-Driven Compatibility

**Contract testing** is critical under both repository strategies. A provider "passing unit tests" does not prove consumers can still read responses or events after a change.

### HTTP Contracts

What consumer Orders actually needs from Payments:

```http
GET /internal/payments/pay-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "paymentId": "pay-42",
  "status": "SUCCEEDED"
}
```

The consumer contract specifies the behavior Orders relies on; provider verification runs against the Payments implementation and corresponding states. If the provider changes `status` into an incompatible object, the gate must catch it before release.

### Event Contracts

With Kafka, RabbitMQ, or an event bus, contracts cover schema, topic, key, partitioning assumptions, event semantics, versioning, ordering, and duplicate handling. Schema registries and compatibility checks help, but cannot guarantee every semantic change is valid. Changing `amount` from "minor currency units" to "major currency units" keeps the data type identical while still breaking business logic.

### Linking Contracts to the Repo Model

- **Monorepo:** a PR can modify the provider, consumer, and contract together; CI checks all affected consumers before merge.
- **Polyrepo:** consumers publish expectations to a broker/registry or artifact; provider CI verifies active consumer versions. Contracts may reside in a dedicated repo or be owned per consumer depending on workflow.
- **Both:** runtime can host multiple versions simultaneously; verification must target deployed and soon-to-be-deployed environments, not just the latest branch.

Contract tests complement integration/E2E tests; they do not replace auth, TLS, networking, and business journey verification.

## 14. Cross-Service Change Frequency: Signals to Measure

Suppose a team audits 40 recent changes:

| Example Metric | Hypothetical Value |
| --- | ---: |
| PRs affecting only a single service | 26 |
| PRs requiring edits to at least two services | 10 |
| PRs touching only tooling/contracts/shared libraries | 4 |
| Cross-service changes caused by breaking contracts | 7 |
| Median lead time to coordinate three PRs across repos | 3 days |
| Median lead time for a single-service change | 4 hours |

These are **illustrative figures, not real measurements**. If most cross-service changes occur because providers break contracts, moving to a monorepo aids review but does not fix the lack of versioning. If cross-service changes stem from upgrading a foundational library and CI already has a solid dependency graph, a monorepo can reduce duplicated work.

Measure:
- **Cross-service change rate:** percentage of changes requiring edits to two or more services.
- **Coordination lead time:** wait time for cross-repo approvals and merges.
- **Independent deploy rate:** percentage of releases updating only a single service.
- **Change failure rate:** deployment failures caused by compatibility or environment issues.
- **Mean time to restore:** time to roll back/recover after an incident.
- **CI feedback latency:** time from commit to actionable results.
- **Shared dependency lag:** consumers lagging behind critical security patches.
- **Ownership clarity:** whether contract changes have clear owners, providers, and consumers.

Never make "fewer repos" or "fewer PRs" the end goal. The goal is reducing coordination time **while preserving correctness and release independence**.

## 15. Weighted Criteria Selection Matrix

One decision approach assigns scores from 1–5 based on organizational reality:

| Criterion | Monorepo Often Favored When | Polyrepo Often Favored When |
| --- | --- | --- |
| Atomic source changes | Many changes require editing multiple services simultaneously | Most changes stay encapsulated within individual services |
| Source code access control | Teams share uniform source visibility | Strict permission boundaries needed per team/vendor |
| Release autonomy | Teams accept a shared repo with isolated service pipelines | Teams want independent pipeline/release governance |
| Build infrastructure | Strong affected-target graph/caching exists | Diverse build toolchains without a unified platform |
| Shared dependency updates | Frequent system-wide refactoring is needed | Libraries are stable, well-published, and well-versioned |
| Compliance/security | Uniform repository policies | Repositories require distinct audit/retention/secret policies |
| Developer experience | Rapid cross-service navigation is needed | Developers typically work on one or a few services |
| Cross-team coordination | One team or tightly collaborating teams | Multiple teams with clear contracts and independent ownership |

How to apply:
1. Pick key criteria and assign weights—for instance, security boundaries outweigh local build speed in tightly regulated organizations.
2. Score based on actual workflow data, not purely technical beliefs.
3. Dry-run scenarios like upgrading a shared library, modifying an API, and shipping a production hotfix under viable options.
4. Review hard-to-change assumptions: access controls, team boundaries, and pipeline topology.
5. Select the option with the lowest coordination cost **within non-negotiable constraints**.

There is no threshold like "over 20 services requires polyrepo" or "under 10 services requires monorepo." Scoring clarifies tradeoffs; it does not make the decision for humans.

## 16. Selection Example for an E-Commerce Organization

Suppose an organization has three teams:
- **Commerce Team:** manages Orders, Cart, and Inventory; frequent cross-changes along the checkout journey.
- **Payments Team:** handles payment processing with restricted access, separate audits, and independent releases.
- **Platform Team:** builds tracing, build conventions, API guidelines, and CI infrastructure.

A reasonable **hybrid** approach could look like:

```text
commerce-core.git
  services/orders/
  services/cart/
  services/inventory/
  contracts/checkout/

payments-service.git
  src/
  contracts/payment/

platform-libraries.git
  tracing/
  security-starter/
  build-conventions/
```

Commerce can coordinate fast refactors in one repo, Payments retains isolated access and pipelines, and Platform publishes libraries. Under this model, workflows still enforce:
- Orders ↔ Payments communicate via versioned APIs/events.
- Payments never accesses Orders' DB schema directly.
- All shared libraries publish immutable versions or equivalent compatibility mechanisms.
- Traces/metrics follow the checkout journey across repositories.
- Designated owners verify critical E2E checkout flows and handle cross-team incidents.

Hybrid is not the default choice. It adds complexity at repo boundaries, yet fits well when **teams operate under different coordination needs and access rules**. Rather than forcing the entire system into one mold, closely collaborating bounded contexts can be grouped while isolating areas requiring separate governance.

## 17. Impact on Local Development Environments

### Monorepo

Benefit: developers clone once, locate contracts, and edit multiple services on the same branch. However, local environments become heavy if developers attempt to run the entire system.

Provide:
- Commands to run a single service with minimal dependencies.
- Docker Compose or Testcontainers profiles for a related group of services.
- Build caching and explicit task targets to avoid starting every service.
- Scripts to generate mock data and seed DBs by test namespace/tenant.
- Documentation identifying impacted services when editing shared contracts.

### Polyrepo

Developers typically check out one service and 1–2 dependent repos. If every repo uses different tool versions, onboarding becomes cumbersome.

Provide:
- A developer portal/service catalog to locate repos, owners, APIs, and environments.
- Versioned bootstrap scripts rather than outdated copy-paste commands.
- Contract artifacts/sandboxes or reliable mock servers.
- Ephemeral environments for multi-service testing.
- Mechanisms linking traces/release versions across repositories.

**Never require developers to run the entire production topology on a laptop** just to edit an endpoint. Minimal local setups can differ from repo and production topologies.

## 18. Permissions, Security, and Supply Chain

A repository is a Git management boundary, not a runtime security firewall.

**Monorepo considerations:**
- Read access: many hosting platforms grant repo-wide read permissions; CODEOWNERS does not restrict source reads.
- CI workflows: edits in one directory must not automatically gain access to deploy secrets for every service.
- Trusted runners and permissions: enforce least privilege per job/environment.
- Artifact provenance: track which image was built from which path, commit, and dependencies.
- Shared libraries: vulnerabilities in build logic can affect numerous services.

**Polyrepo considerations:**
- Standardize dependency scanning, SAST, secret scanning, and branch protection.
- Version CI templates; prevent repos from falling behind on outdated versions.
- Audit who holds permissions to publish images/artifacts in each repo.
- Enforce artifact signing, SBOMs, and vulnerability response policies across repos.
- Secrets/tokens used for cross-repo automation must not hold unnecessarily broad privileges.

**Never store secrets in source code**, whether monorepo or polyrepo. Secret Managers, workload identities, CI environments, and rotation processes remain separate security architecture concerns. Splitting repositories does not guarantee container images or service accounts are properly isolated.

## 19. Coordinating a Cross-Service Change: Pattern

Example: Payments adds a `PENDING_REVIEW` status; Orders and Notifications must understand the new status.

### In a Monorepo

```text
Ticket: PAYMENT-341
  1. Update contract + compatibility tests
  2. Update Orders consumer to handle PENDING_REVIEW
  3. Update Notifications template/logic
  4. Update Payments producer
  5. CI verifies affected components and provider/consumer contracts
  6. Merge one PR once source is valid
  7. Deploy compatible consumers first
  8. Deploy producer emitting new state
  9. Observe and conclude migration
```

Steps 7–9 still execute sequentially and may span multiple deployments even though the source lives in a single commit.

### In a Polyrepo

```text
Ticket: PAYMENT-341
  - contracts.git PR → release contract 1.7
  - orders.git PR → support PENDING_REVIEW
  - notifications.git PR → support new status
  - payments.git PR → start emitting new status

  Dependency gate:
    consumers deployed compatible
         ↓
    producer may emit new state
```

If the provider merges early before it is allowed to emit the new state, use a feature flag or compatibility mode with a clear owner and deadline. Never treat "PR merged" as an automatic signal to emit incompatible data.

Both models require a **release coordination record** capturing owners, contracts, deploy order, usage tracking locations, rollback plans, and retirement criteria for legacy behavior.

## 20. Rollback and Independent Releases

Rollback must consider data and message compatibility, not merely container images:

- The new producer already emitted events with the new schema; can a rolled-back old consumer still read them?
- A DB migration ran; was the old schema dropped? Never roll back by dropping newly written data.
- One service switched to a new contract version; do remaining services maintain compatibility?
- Does a faulty canary in one service break the entire journey?
- Can retries, queues, and historical events be replayed after rollout?

Sound practices:
1. Every service maintains immutable image digests, revisions, and deployment records.
2. Every contract change defines a clear support window.
3. Roll back a service only when the target version remains compatible with current data/producer state.
4. Test mixed-version combinations (old/new) as needed.
5. If rollback is unsafe due to data migrations, choose a forward fix or a predefined recovery procedure.

**Independent deploy** means a service can release without requiring simultaneous deployments of all other services; it does not mean skipping notifications or contract checks. It is a property of architecture and release discipline, not an automatic byproduct of separate repositories.

## 21. Migrating from Monorepo to Polyrepo

As an organization grows and needs independent permissions/pipelines, a service can be extracted from a monorepo in sequence:

1. **Clarify boundaries:** the service owns its data, APIs, deployments, and dependencies. Do not migrate while still depending on internal source of another service.
2. **Publish contracts and shared libraries:** replace boundary-violating source dependencies with versioned artifacts or generated clients.
3. **Create the target repository:** configure CI, branch protection, secret scanning, CODEOWNERS, and reproducible toolchain builds.
4. **Migrate source/history as planned:** preserve relevant history via Git tooling when needed for audit; avoid rewriting production branches without a plan.
5. **Establish an independent pipeline:** build/test/image publish/deploy dedicated to the service, with provenance.
6. **Run in parallel under control:** verify binaries/artifacts and contracts during the transition; prevent two pipelines from deploying the same service concurrently.
7. **Transfer ownership:** update the service catalog, runbooks, dashboards, incident contacts, and CI permissions.
8. **Decommission old build paths:** once verified, remove obsolete targets and workflows in a controlled manner.

Common pitfall: splitting a Git folder into a new repo while forgetting the service still relies on internal build logic, version catalogs, or generated code. Resolve that coupling beforehand.

## 22. Migrating from Polyrepo to Monorepo

When multiple repos coordinate too tightly and tooling fragments, consolidate in steps:

1. Choose logical groupings by bounded context/team rather than blindly merging the entire company.
2. Design a clean directory layout to prevent package, module, and config file collisions.
3. Choose how to import history: preserve per-repo history for auditing, or take a snapshot with documented origins and mappings.
4. Standardize toolchain/build conventions without forcing every service into a single runtime process.
5. Establish CODEOWNERS, path-level CI, dependency graphs, and policies for shared library changes.
6. Keep image, version, and deploy units separate per service.
7. Verify artifacts before/after migration and check compatibility.
8. Migrate pipelines service by service; disable old repo workflows only after deployments from the new repo succeed.
9. Record revision mappings to trace incidents spanning pre- and post-migration.

A monorepo must never become an excuse to discard versioning and contract tests. Services retain independent lifecycle rights.

## 23. When Should You Postpone Changing Repositories?

Several symptoms commonly blamed on the Git model actually originate elsewhere:

| Symptom | Likely Real Cause | What to Check First |
| --- | --- | --- |
| Every release requires deploying 10 services | Breaking APIs, shared DBs, or uncontrolled distributed transactions | Contract compatibility and domain boundaries |
| Monorepo PRs are painfully slow | CI runs all tests, lacking cache/affected graph | Targeted CI, build cache, parallelism |
| Polyrepo security updates lag | Missing dependency bots and service catalogs | Artifact versioning, ownership, upgrade automation |
| Teams constantly hit merge conflicts in one file | Shared configuration or unclear module ownership | Separate configs and define ownership |
| Staging E2E tests are flaky | Shared test data, async timing, environment drift | Test isolation, tracing, deterministic waits |
| Service hotfix cannot roll back independently | Incompatible DB migrations and events | Expand/contract, deployment policy |
| Secrets leak across workflows | Overly broad CI permissions | Least privilege and environment secrets |
| Hard to trace cross-service bugs | Missing release inventory/observability | Tracing, image digests, and service catalog |

Switching between monorepo and polyrepo is a major workflow and toolchain disruption. If coupling remains intact, you may simply shift costs from CI to humans, or from many PRs to excessive whole-repo test runs.

## 24. Decision Checklist for Architecture Teams

Before choosing a model, discuss and document:

- **Team ownership:** does each service have an owner, reviewers, on-call, and deploy permissions?
- **Change locality:** do most changes stay within one bounded context or span several?
- **Deployment autonomy:** can individual services release and roll back while staying compatible?
- **Contract maturity:** are OpenAPI/event schemas/consumer-driven tests versioned and verified?
- **Shared libraries:** do shared dependencies have versions, owners, release processes, and impact graphs?
- **CI performance:** do we build/test only affected targets or always run everything?
- **Security and access:** are there requirements for separate code read permissions, CI secrets, or compliance?
- **Developer workflow:** how long do onboarding, local setup, code search, and cross-service debugging take?
- **Operational evidence:** do dashboards show which revision/image digest is running?
- **Migration cost:** if switching repos, who maintains history, pipelines, ownership, catalogs, and rollback paths?

Answers must tie back to **real scenarios**. For example, "we deploy Payments independently 20 times a month, change contracts once a quarter, and require isolated read access" is a concrete argument for polyrepo. "Commerce Team modifies Orders and Inventory together in two-thirds of features, backed by strong affected-target CI" is a concrete argument for co-locating them in a monorepo.

## 25. Exercises and Practical Scenarios

### Exercise 1 — Identifying Boundaries

A single repository holds 12 services, each with its own Docker image, database, and pipeline. Explain why these can still be true microservices, and identify what factors would destroy release independence even if all 12 services lived in separate repositories.

### Exercise 2 — Proposing a Strategy for 3 Teams

Commerce manages Orders/Inventory which frequently change together; Payments has high security requirements and independent releases; Platform builds a tracing library. Propose monorepo, polyrepo, or hybrid, sketch the source layout, and define ownership, contracts, and CI boundaries.

### Exercise 3 — Designing Affected-Target CI

In a monorepo, a PR modifies only `libraries/security-starter`. Orders, Payments, and Inventory use this library; Search does not. Describe how a dependency graph selects targets to test and specify conditions that must trigger a full regression instead of relying solely on path filters.

### Exercise 4 — Non-Disruptive Contract Change

Payments wants to rename status `AUTHORIZED` to `RESERVED`. Outline the sequence of updates to the contract, consumers, producer, versioning, and rollout so two consumer versions can operate during migration. Discuss rollback feasibility once new events have been emitted.

### Exercise 5 — Spanning Multiple Repositories

One change requires three PRs across three service repos. Design a release coordination record containing linked issues, owners, dependency gates, testing, deploy ordering, and how to verify environments have transitioned to compatible versions.

### Exercise 6 — Behavior-Preserving Migration

Plan the extraction of Orders from a monorepo into its own repository. List everything that must remain unchanged: API contracts, database ownership, image provenance, CI gates, deployments, observability, access controls, and source history mapping.

## 26. Summary and Application Principles

- **A repository is a source control and coordination boundary; service and deployment are separate architectural boundaries.**
- **Monorepo excels when related changes benefit from joint review** and the organization operates affected-target CI, build graphs, and path-based ownership.
- **Polyrepo excels when ownership, access, and release cadences are genuinely independent**, supported by mature contracts, versioning, and a service catalog.
- **Shared commits do not create atomic deployments.** All microservices still require backward/forward compatibility and expand/contract migrations.
- **Shared code and database coupling must respect boundaries**, avoiding dependency cycles disguised as reuse.
- **CI/CD must reflect real dependencies and risks**, avoiding blind full builds or missing affected consumers when only contracts change.
- **Hybrid can be a deliberate choice** when some bounded contexts collaborate tightly while other services require separate governance.
- **Decide using data:** change locality, coordination lead time, independent deploy rate, access constraints, and CI cost.

The deciding question is: **Which organization model enables teams that truly must coordinate to work faster and safer, while still allowing each service to release and recover according to its own contracts?**

### Further Reading

- GitHub — About code owners: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners
- GitHub Actions — Workflow syntax: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
- Gradle — Multi-project builds: https://docs.gradle.org/current/userguide/multi_project_builds.html
- Gradle — Build cache: https://docs.gradle.org/current/userguide/build_cache.html
- Martin Fowler — Monorepo: https://martinfowler.com/articles/monorepo.html
- Google SRE Workbook — CI/CD and release engineering: https://sre.google/workbook/release-engineering/
- Pact — Consumer-driven contract testing: https://docs.pact.io/

Layouts, metrics, and workflows in this lesson are illustrative. When applying them, adapt to your organization's actual repository permissions, CI platform, Gradle or build system, active contracts, and release policies.
