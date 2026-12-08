# Independent Pipelines per Service and Conditions for Autonomous Releases

## 1. Context and Objectives

In a microservices architecture, each service is responsible for a business capability, has its own change lifecycle, and is typically owned by one team. If every service must wait for the same monolithic pipeline or the same deployment window, the system remains coupled to a shared release cadence even though the codebase has been split.

An **independent pipeline** is an automated flow for verification, packaging, and deployment dedicated to a specific service. **Autonomous release** is the ability of the team owning a service to decide when to promote a qualified version to a target environment, within shared safety rules. Autonomy does not mean bypassing testing, security, integration contracts, or recoverability.

After this lesson, learners will be able to:
- Distinguish independence across source code, builds, pipelines, artifacts, and deployments.
- Design the path from commit to production for each microservice with clear control gates.
- Identify the conditions required to release a service without synchronizing a system-wide release.
- Handle API, event, and data schema compatibility during mixed-version releases.
- Choose rollout, observability, and recovery strategies aligned with change risk.

## 2. What Does True Independence Mean?

A service may live in its own repository and still fail to release independently if it must use the latest shared library version, wait for another service to upgrade an API, or require every team to meet and sign off on a release train. Conversely, multiple services living in a monorepo can still release independently if the build and deployment systems accurately scope the impact.

| Aspect | Independence Goal | What Must Remain Shared |
| --- | --- | --- |
| Source code | A change in service A does not trigger a release of B by default | Code standards, review rules, dependency management |
| CI | A has its own test suite, build, and results | Pipeline templates, minimum quality rules |
| Artifact | A produces an immutable image/package with its own identity | Registry, artifact signing, provenance, and SBOM |
| CD | A deploys and rolls back independently, with its own release history | Authorization mechanisms, environment configuration, observability |
| Business capability | A can evolve its interface in a compatible manner | Producer-consumer contracts, deprecation policy |
| Operations | Team A owns A's errors and SLOs | Production safety policies and cross-service incident handling |

The desired model is **autonomy within platform guardrails**: the platform team provides the deployment rails and mandatory controls, while the service team chooses when to release once those conditions are met.

## 3. Reference CI/CD Flow for a Microservice

~~~mermaid
flowchart TD
    A[Service commit or pull request] --> B[Lint, unit tests, code checks]
    B --> C[Build and security checks]
    C --> D[Integration and contract tests]
    D --> E[Package immutable artifact]
    E --> F[Push artifact to registry]
    F --> G[Deploy to verification environment]
    G --> H[Smoke tests and compatibility checks]
    H --> I{Release gate passed?}
    I -- No --> J[Block release and generate actionable signal]
    I -- Yes --> K[Progressive rollout in production]
    K --> L{Operational signals stable?}
    L -- No --> M[Halt rollout, rollback or roll forward]
    L -- Yes --> N[Expand traffic and finalize release]
~~~

These stages can be implemented using GitHub Actions, GitLab CI, Jenkins, or an equivalent system. The diagram above illustrates **responsibility relationships**, not a requirement that each service own a separate CI tool.

**CI on pull requests** verifies that changes can be merged safely. **CI on the release branch** builds, stores, and identifies the artifact. **CD** promotes the exact verified artifact across environments; avoid rebuilding from fresh source code in each environment because the output may differ.

A useful pipeline must produce evidence: commit, version, image digest, test results, dependency scan records, target environment, approval history (who or which policy approved), and rollout outcome.

## 4. Triggering Only the Services That Need to Run

**Multi-repository:** the catalog-service pipeline is triggered by changes in the catalog-service repository, related configuration/secret updates, and authorized manual or scheduled triggers.

**Monorepo:** the catalog-service pipeline watches paths belonging to the service and its actual build dependencies. Changes to a shared library must trigger checks for the services that actually depend on that library; unrelated README edits should not cause mass releases.

Example declarative trigger convention:

~~~yaml
service: catalog-service
ci_triggers:
  - pull_request_affecting: services/catalog/**
  - dependency_change_affecting: services/catalog
  - scheduled_security_scan
cd_trigger:
  - successful_build_on_protected_main
artifact:
  image: registry.example/catalog-service
  identity: immutable_digest
~~~

This is an **illustrative configuration**, not syntax that can be loaded directly into a CI tool. During implementation, you must define the dependency graph, deployment configuration paths, image versioning, and trigger permissions. Do not let A's pipeline execute a deploy command for B just because both services depend on the same library.

## 5. Quality Control Gates for Each Pipeline

Each gate must answer: **what is being checked, what evidence proves it passed, who handles failures, and whether progression is allowed**.

| Stage | Suggested Conditions | On Failure |
| --- | --- | --- |
| Review and build | Protected branch; required reviews; repeatable build | Do not merge or do not create release |
| Unit/static analysis | Unit tests, lint, quality rules, and critical bug detection meet thresholds | Block build |
| Security/supply chain | Dependency scan, secret scan, image scan, license rules, valid provenance | Block on policy violation; exceptions must be time-bound and recorded |
| Integration | Tests against database, broker, and key adapters in a controlled environment | Block artifact progression |
| Contract | New version's API/events still satisfy supported consumer contracts | Block breaking change release |
| Deployment verification | Startup, readiness, migration, smoke tests, and config/secrets validation succeed | Block promotion |
| Production rollout | SLO, error rate, latency, saturation, and business signals within policy thresholds | Pause, rollback, or roll forward |

Specific thresholds must be derived from business requirements, risk levels, and the actual SLOs of each service. A shared policy may mandate categories of checks, but should not enforce an arbitrary latency value across every service.

Some heavy integration checks or chaos tests can run on a schedule or before high-risk changes; not everything belongs on the fast path of every commit. It must be clearly specified which tests are mandatory **release gates**, which are supplementary signals, and what policy governs late-discovered issues.

## 6. Immutable Artifacts and Provenance Traceability

Core principle: **build once, release the exact same artifact**.

1. CI builds the image/package and attaches a version identifier along with the commit hash.
2. The registry stores artifacts by immutable digest. Tags can be convenient for lookup, but do not replace digests.
3. The pipeline records test results, provenance, SBOM, or signatures according to organizational policy.
4. CD promotes the exact approved digest across environments. Differences between staging and production lie in managed configuration, not in a rebuild.
5. Every deployment records the service, environment, before/after digest, timestamp, triggering person or automation, and observed outcome.

Example release history: catalog-service version 2.8.4 points to digest sha256:...; production is running 2.8.3; the transition affects only the catalog-service deployment. When an incident occurs, this history identifies exactly what changed and which artifact can be restored.

Do not embed secrets in images or logs. Use a secret manager, workload identity, least privilege, and short-lived credential issuance such as OIDC when supported by the platform. Strictly separate build permissions, registry write permissions, and production deployment permissions.

## 7. Conditions for a Service to Release Autonomously

A service can only achieve genuine independent releasability when it satisfies **all** of the following condition groups simultaneously.

### 7.1. Clear Ownership Boundaries

A team owns the service's code, pipeline, configuration, data, operations, and incident response. Deployment resources, namespaces, service accounts, and CI/CD permissions are sufficiently isolated so that releasing A cannot accidentally overwrite B. Shared infrastructure continues to be managed under shared standards.

### 7.2. Compatible Inter-Service Contracts

A new API must preserve committed behavior for older consumers during the compatibility window. REST/gRPC contracts can be verified with contract tests; events require schema evolution rules. Never assume the producer and all consumers upgrade at the same time.

Example response change: previously GET /products returned id and name; the new version adds an optional field category. Older consumers can usually still read it. Conversely, removing name, changing the type of id, or altering status semantics can be a breaking change even if both services still build successfully.

Safe process for removing an old field:
1. Add a new compatible path and publish the new contract.
2. Migrate consumers to use the new path and monitor versions still consuming the old field.
3. Remove the old field only after the support window ends and evidence confirms no remaining dependent consumers.

### 7.3. Data Changes Without Mandatory Lockstep

Services should preferably own their own schemas and write permissions. For migrations, use the **expand → migrate → contract** strategy:
- **Expand:** add new columns/tables/fields in a way that keeps the old application working.
- **Migrate:** deploy compatible read/write code, gradually backfill old data, and verify completeness.
- **Contract:** remove old structures after confirming the old version is no longer in use.

Migrations must have appropriate idempotency, assessment of lock duration and production load, and a plan for partial execution failures. Application rollback does not automatically reverse a destructive migration; if safe reversal is impossible, a **roll forward** plan is required.

### 7.4. Ability to Operate Under Mixed Versions

During rolling/canary deployments, old and new instances coexist. Callers and callees may also run different versions. Pay attention to timeouts, bounded retries, idempotency, circuit breakers, duplicate event handling, and message compatibility. These measures reduce dependency on simultaneous deployment timing.

### 7.5. Sufficient Operational Evidence for Decisions

Have health/readiness probes, logs with correlation IDs, tracing, and metrics broken down by service/version. Every release needs visibility into which version produces errors, which users or flows are affected, and which thresholds trigger a rollout halt.

### 7.6. Transparent Release Rules

Clearly define when promotion can be automated, when manual approval is required (for example, high-risk data changes), who has override authority, how approval trails are stored, and how emergencies are handled. Gates may vary by risk level while sharing the same CI/CD platform. Do not turn waiting for a centralized release meeting into the default condition for every minor change.

## 8. From Deploy to Release: Rollouts and Feature Flags

**Deploy** is placing the new runtime artifact onto infrastructure. **Release** is exposing the new behavior to users or dependent systems. These two moments can be decoupled using feature flags or traffic routing.

- **Rolling update:** replaces instances incrementally; suitable for compatible changes with strong observability.
- **Canary:** routes a small percentage of traffic to the new version, compares signals against a baseline, and then ramps up gradually.
- **Blue/green:** maintains two running environments and switches traffic once the new version qualifies; requires accounting for cost and data impact.
- **Feature flag:** deploys code first and enables the feature selectively by cohort or schedule; includes a flag cleanup mechanism to prevent technical debt.

Illustrative canary rule: roll out to 5% of traffic, monitor error rate, p95 latency, saturation, and transaction success rate over a defined observation window; if error budgets are breached or critical errors arise, halt automatically; if signals remain stable, shift to 25%, 50%, 100%. **Percentages and thresholds here are examples only**; production must use actual traffic volume, SLOs, and business characteristics.

Do not look solely at HTTP 200. A payment service might still respond with 200 while recording incorrect transactions. Release gates must combine infrastructure metrics, request quality, and business indicators.

## 9. Rollback, Roll Forward, and Incident Handling Paths

Design release stop mechanisms before the first release:

- **Artifact rollback:** when the new version causes errors and data/contracts remain compatible, route traffic or deployment back to the latest stable digest.
- **Roll forward:** when data has already been transformed or reversing a migration is dangerous, deploy a new compatible fix, optionally disabling the faulty feature temporarily.
- **Kill switch/feature flag:** disable new behavior rapidly without replacing the entire image if designed upfront.
- **Investigation:** use deployment markers, tracing, logs, alerts, and event timelines to correlate errors with versions.
- **Postmortem:** document root causes and improve tests/gates/runbooks based on concrete evidence.

Rollback pipelines must be tested periodically under representative conditions. Never claim that a rollback button can undo every migration, already-emitted event, or external business side effect.

## 10. Dependency Patterns That Break Autonomous Releases

| Dependency | Symptom | Remediation |
| --- | --- | --- |
| Shared database | Two services directly modify the same table | Separate ownership, use APIs/events and a data migration plan |
| Shared library requiring lockstep versions | Releasing A always forces upgrading all services | Version the library, keep APIs compatible and dependencies independent |
| Breaking API/event | Deploying A immediately breaks B | Contract tests, support old versions during transition window |
| Centralized release train | Every change waits for a common release date | Automated per-service gates; approval aligned with risk and ownership |
| Monolithic pipeline | One job rebuilds/deploys the whole system | Separate triggers, artifacts, promotions, and release history per service |
| Shared config/secrets lacking isolation | Deploying A overwrites B's configuration | Separate IaC/manifests per service, RBAC policies, and reviews |
| Sole reliance on end-to-end tests | Small changes wait extensively for full-system tests | Shift contract and integration checks to each service; reserve E2E for critical journeys |

Cross-service coordination is still occasionally required for changes with cross-cutting impact. **Autonomy** is about minimizing changes that force coordination, not denying scenarios like shared migrations, underlying protocol shifts, or severe incidents.

## 11. Timeline Example: catalog-service

Suppose a system consists of catalog-service, cart-service, and order-service. The catalog team wants to add a product category field while keeping the old API compatible.

1. **Code review:** the team updates catalog code and tests, adding an optional field to the response contract. The pull request runs catalog's CI; contract tests confirm cart and order can still read valid responses.
2. **Build:** the pipeline builds the catalog-service image from the merged commit, runs dependency/image scans, and publishes an immutable digest to the registry.
3. **Staging:** CD deploys catalog using that digest; runs smoke tests, verifies any column-addition migration if needed, and executes catalog read business tests.
4. **Production canary:** shifts a fraction of traffic to the new version; monitors request latency, errors, product view operations, and database signals.
5. **Promote:** if thresholds pass, increases traffic to 100%, logs the release record, and notifies via the owning team's channel.
6. **Incident:** if catalog read errors spike, halts the canary, shifts traffic back to the old version or toggles the flag off, and preserves artifacts/data for investigation.

Cart and order do not need to rebuild or redeploy because the contract remains compatible. If catalog wanted to change the semantics of product codes, the team would need to design a compatibility phase and verify consumers upfront; all pipelines passing green does not guarantee such a business change is safe.

## 12. Responsibility Model Between Service Teams and Platform Teams

The **platform team** provides runners, registries, pipeline templates, secret management, policy engines, observability stacks, GitOps/deployment controllers, network policies, and minimum verification standards. They manage platform reliability and shared infrastructure changes.

The **service team** owns code, tests, API contracts, database migrations, SLOs, dashboards, alerts, service-specific rollout thresholds, operational documentation, and policy-compliant release decisions. Pipeline templates must allow valid risk-based configuration without letting individual teams bypass core security gates.

A well-designed golden path scaffolds the pipeline automatically when creating a new service: test skeleton, build, scan, artifact publishing, deploy, smoke/canary, telemetry, and rollback runbook. This scales autonomy without spawning dozens of inconsistent pipelines.

## 13. Measuring Effectiveness

Do not evaluate solely by deployment count. Track these together:

- **Deployment frequency:** rate of successful releases per individual service.
- **Lead time for changes:** time from code change to running in production.
- **Change failure rate:** percentage of releases causing disruption or requiring remediation.
- **Failed deployment recovery time:** time to recover after a faulty deployment.
- **Pipeline feedback time:** time until developers receive build and test results.
- **Release coordination rate:** percentage of single-service changes requiring updates or approvals from other services.
- **System quality:** SLOs, error budgets, security, and key business metrics.

If deployment frequency rises while change failure rate and customer incidents spike, the process is missing its goal. Conversely, overly slow gates can push teams toward manual workarounds; optimize feedback speed while preserving safety evidence.

## 14. Practice Exercise

A system has three services: account, catalog, and checkout. Checkout calls account and catalog; all three share a monorepo. Requirement: allow the catalog team to release an addition of an optional field without redeploying checkout.

Design the following:
1. Path/dependency conditions so only relevant pipelines run, including when a shared library changes.
2. Unit, integration, contract, security, and smoke test gates for catalog.
3. How artifact digests, release records, and separated secrets/deploy permissions are stored.
4. Conditions to start a canary and signals to automatically halt the rollout.
5. The sequence required next time if the team wants to remove a field currently used by an older checkout version.

A satisfactory design must demonstrate that catalog's pipeline can reach production with a compatible contract while breaking changes are caught prior to release. Specify how to handle irreversible migrations or events rather than simply writing "rollback".

## 15. Key Takeaways

- Splitting services is only worthwhile when they can be **built, verified, deployed, and operated on independent versions**.
- Autonomy always pairs with contract compatibility, ownership, security policies, and observability.
- Immutable artifacts combined with test evidence make a release traceable and trustworthy.
- Progressive delivery, feature flags, and rollback/roll-forward plans reduce deployment risk.
- The ultimate goal is delivering small changes to users quickly, safely, controllably, and without dragging along a system-wide release.
