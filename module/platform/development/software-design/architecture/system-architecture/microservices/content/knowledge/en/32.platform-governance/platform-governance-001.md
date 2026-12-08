# The Role of the Platform Team in Supporting Self-Service Development

In an organization using a microservices architecture, each development team may own several services, APIs, consumers, databases, and separate deployment pipelines. To create a new service, a developer must figure out how to set up a repository, request CI/CD permissions, create a namespace, provision secrets, configure monitoring, register a domain name, set up network policies, and write operational documentation. When every team repeats these steps differently, the organization faces two problems: **development velocity decreases** and **security/operational consistency suffers**.

The **platform team** solves the repetitive complexity by providing an **internal platform product** so that development teams can self-serve within governed boundaries. Instead of filing a ticket for every operation, developers can choose a "golden path" (*golden path/paved road*), generate a service from a template, provision a test environment, deploy through a pipeline, view documentation, and diagnose incidents. The platform provides automation, identity, policy, and observability; the team owning the service remains responsible for the code and business outcomes.

This lesson focuses on the **role, product, responsibility boundaries, architecture, deployment workflows, and effectiveness metrics** of the platform engineering team in a microservices organization. Tools such as Kubernetes, Backstage, Terraform, Argo CD, or cloud services are merely selectable implementation choices; the goal is not to build a pretty portal, but to reduce cognitive load and make the safe path to deployment the easiest one to use.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a platform team exists and what **governed developer self-service** means.
2. Distinguish platform engineering from DevOps, SRE, infrastructure operations, security, and product teams.
3. Identify the platform's internal customers, the tasks developers commonly perform, and the problems to solve first.
4. Design an Internal Developer Platform (IDP) comprising a portal/API, service catalog, templates, CI/CD, provisioning, observability, and governance.
5. Define golden paths for creating a microservice, database, preview environment, pipeline, and day-2 operations.
6. Apply guardrails using policy-as-code, IAM/RBAC, quotas, selective approvals, and audit trails.
7. Establish clear responsibility contracts between the platform team and service teams, including during incidents.
8. Choose the right level of abstraction without hiding important infrastructure details.
9. Measure time-to-first-deploy, lead time, change failure, reliability, adoption, and developer experience in a balanced way.
10. Build a platform roadmap driven by usage value, avoiding overbuilding features before real demand exists.

## 2. The Problem Before a Self-Service Platform

Suppose there are 25 development teams and around 160 microservices. Each service needs:

- Repository, branching/pull request conventions, and code quality checks.
- Container image, registry, and dependency management.
- CI pipeline, artifacts, and release process.
- Kubernetes Deployment, namespace, resources, health probes, ingress, and service discovery.
- Database, queue/topic, cache, or object storage.
- Secrets, workload identity, IAM, and network policies.
- Tracing, metrics, logging, dashboards, and alerting.
- Runbooks, service catalog, ownership, on-call, and onboarding documentation.
- Cost, security, backup, retention, and disaster recovery policies.

If each team builds these components independently:

- The same infrastructure bug can be repeated across dozens of repositories.
- Some services deploy quickly but lack alerts, RBAC, or rollback.
- New developers spend days just learning "the right way to deploy".
- The platform/infrastructure team is overwhelmed with tickets to create namespaces, databases, and permissions.
- Security has to manually inspect many inconsistent deployments.
- Finding the service owner, API contract, SLO, and dependencies is slow.
- Changing a shared policy requires editing every pipeline individually.
- Infrastructure costs rise due to missing defaults and lack of per-team visibility.

Self-service does not mean developers receive arbitrary admin permissions. It means **valid, repeatable, pre-designed requests can be executed via reliable workflows with automated checks and observable outcomes**.

## 3. What Platform Engineering Is, and What It Is Not

**Platform engineering** is the practice of building, operating, and evolving a set of internal capabilities packaged as a product to help teams build and run software safely and faster, with less need to understand every infrastructure detail.

Distinguishing several roles:

| Role | Primary goal | Examples |
|---|---|---|
| **Product/service development team** | Build and operate capabilities that deliver business value | Order Service, Billing API, Notification Worker |
| **Platform team** | Provide self-service workflows and shared abstractions | Service template, provisioning API, deployment workflow |
| **SRE** | Reliability, SLOs, incident response, and operational automation | Error budgets, alerting, capacity, reliability practices |
| **Infrastructure/operations** | Foundational infrastructure capacity, operating clusters/networks/storage depending on org model | Kubernetes clusters, network, backups |
| **Security/IAM** | Security policies, identity, access control, and compliance evidence | Identity federation, policy, secret governance |
| **Architecture enablement** | Guide cross-team technical standards and contracts | API conventions, data ownership, integration patterns |
| **Developer experience (DevEx)** | Optimize the development journey and reduce tool/process friction | Documentation, templates, feedback, workflow UX |

In practice, a small organization may combine several functions into one team; a large organization separates them into specialized teams. What matters is **clarity of products and responsibilities**, not department names.

### 3.1. Common Misconceptions

- "Having Kubernetes means having a platform": Kubernetes provides infrastructure primitives, but does not by itself solve service creation paths, permissions, docs, operational standards, and developer experience.
- "Every operation must go through the platform team": That turns the platform into a helpdesk and bottleneck, contradicting self-service.
- "Use one template for every use case": HTTP, batch, streaming, and stateful workloads have different needs.
- "The platform is responsible for every incident of every service": The platform owns the platform and its contract; service teams still own business behavior, code, and agreed SLOs.
- "The portal is the product": The portal is just an interface; the value lies in working workflows, guardrails, APIs, and support.
- "We have a CLI, so documentation isn't needed": APIs, CLIs, and portals still need descriptions of contracts, errors, examples, and escalation.

## 4. The Platform Is a Product for Internal Users

The platform team must think like a product development team:

1. **Customers:** developers, tech leads, QA, SRE, security, data engineers, product teams.
2. **Jobs to be done:** create a service, deploy safely, discover dependencies, request a database, view logs, roll back, rotate credentials.
3. **Value proposition:** fewer repetitive tasks, fewer hard choices, good defaults, and fast feedback.
4. **Product contract:** supported features, APIs, limits, permissions, SLA/SLO, versioning.
5. **Feedback:** discovery interviews, support tickets, usage telemetry, developer surveys, shadowing.
6. **Roadmap:** prioritize problems with high impact across many teams, not just interesting technology.
7. **Support:** docs, self-diagnostics, issue tracker, on-call, and deprecation schedules.
8. **Adoption:** measure the quality of actual user journeys, not just portal page views.

A good platform enables developers to work **with the platform** rather than **asking the platform for permission** at every step. In high-risk cases, workflows may require approval; approval should be a justified, scoped, and audited checkpoint—not a mandatory manual gate for every change.

### "Customers" May Have Conflicting Needs

- Developers want to create environments immediately.
- Security wants to prevent overly broad permissions.
- Finance wants to control cost.
- SRE wants workloads to have readiness probes, limits, and alerts.
- Platform wants standardization to reduce operational burden.

Self-service design must embed these goals into **defaults and policies**: environments can be created quickly, but only within quota; secrets can be retrieved, but only via proper identity; deployments move fast, but must pass CI checks and limit blast radius.

## 5. Understanding Developer "Cognitive Load"

Every microservice involves many concepts outside the business problem: DNS, TLS, mTLS, connection pools, Kubernetes manifests, IAM roles, pipeline syntax, broker ACLs, storage classes, dashboards. When developers must understand all of these to accomplish a simple task, both development time and error probability increase.

**Cognitive load** is the amount of knowledge and decision-making a team must carry to get work done. The platform does not erase technical details from the world; instead, it **packages repetitive decisions into named, bounded choices with escape hatches when needed**.

Example business need: "I want a Java HTTP service connected to PostgreSQL in staging."

Instead of requiring the developer to hand-write multiple YAML files, the platform can offer choices:

~~~text
Workload type: HTTP API
Runtime: Java
Environment: staging
Database: PostgreSQL
Data class: internal
Availability profile: standard
Team owner: payments
~~~

Upon receiving this input, the system creates the repository, pipeline, workload identity, database instance/schema, health/observability setup, and service catalog record according to policy. Things that truly cannot be auto-decided, such as access to highly sensitive data, still route through a specific approval workflow.

## 6. Internal Developer Platform (IDP): Reference Architecture

An IDP does not have to be a single product. It is usually a set of components connected by a shared contract:

~~~text
                      Developer
               CLI / Portal / IDE / API
                         |
                         v
               Developer Experience Layer
              - catalog, docs, templates
              - workflows, permissions
                         |
                         v
               Platform Control Plane
              - workflow orchestration
              - policies & approvals
              - identity & audit
              - resource ownership
                         |
             +-----------+------------+
             |                        |
             v                        v
     Delivery Capabilities     Resource Capabilities
     - source repository       - namespace/runtime
     - build/test pipeline     - database/cache/broker
     - artifact registry       - secrets/workload identity
     - GitOps/deployment       - DNS/network/storage
             |                        |
             +-----------+------------+
                         |
                         v
                  Runtime Environments
                 clusters, cloud, services
                         |
                         v
             Metrics / logs / traces / cost
                         |
                         v
                Feedback & Governance
~~~

Typical components:

- **Service catalog:** list of services, owners, APIs, dependencies, on-call, SLOs, docs.
- **Self-service portal:** UI to create services, select templates, request resources, and view status.
- **Scaffolding templates:** starter code, CI, Dockerfile, tests, configs, deployment manifests, and docs.
- **Provisioning workflows:** create namespaces, databases, broker topics, cloud storage, secrets/identity.
- **Delivery platform:** CI/CD, artifact signing, GitOps, progressive rollout, rollback.
- **Security and governance:** RBAC/IAM, policy-as-code, approvals, audit, and cost quotas.
- **Operational experience:** dashboards, alerts, health, logs/traces, runbooks, and support.

Not everywhere needs a portal immediately. A small team can start with a repository template, CLI, and workflow API, then add a catalog/portal as discovery needs and service count grow.

## 7. Self-Service Must Have a Clear Contract

A capability is considered self-service when users can execute it end-to-end within permitted scope without messaging an operator to finish the second half.

For example, "Request PostgreSQL database" needs a contract:

| Field | Meaning |
|---|---|
| Input | Owner team, environment, data classification, sizing tier, backup profile |
| Eligibility | Who is allowed to create a database in which environment |
| Policy | Quota, region, encryption, network, naming, retention, approvals |
| Workflow | Validate → provision → verify → register → notify |
| Output | Database reference, connection endpoint, credential mechanism, status |
| Failure | Error code, retry/recovery, cleanup, escalation |
| Ownership | Who is responsible for DB engine, schema, queries, cost, and backups |
| Lifecycle | Upgrade, resize, rotate, suspend, delete, restore |
| Audit | Who requested it, which policy version, resource IDs, outcome |
| SLO | Processing time, success rate, control plane availability |

Users need to know **what is supported, what the output is, and what to do if it fails**. A form that merely "submits a ticket to the platform team" does not qualify as self-service automation, no matter how nice the UI looks.

## 8. Golden Paths: The Safe Default Route

A golden path is a workflow packaged, tested, and supported by the platform team to handle a common use case. It establishes **reliable defaults** so developers do not have to reinvent every part themselves.

Examples of golden paths:

| Workload type | Default capabilities |
|---|---|
| HTTP REST API | Service skeleton, health probes, auth conventions, tracing, CI, deployment |
| gRPC service | Protobuf structure, contract checks, service identity, observability |
| Event consumer | Broker config, idempotency template, DLQ policy, lag alerts |
| Scheduled job | Schedule, concurrency policy, retries, logs/metrics, execution identity |
| Batch data pipeline | Dataset ownership, schema contracts, lineage, checkpoints, costs |
| Public frontend | Build, CDN, caching, TLS, runtime config, monitoring |
| Internal admin tool | Access policy, audit log, environment isolation |

### Design Principles

- Start with **frequently used patterns**, without trying to cover every case.
- Generated templates include minimal checks, not just empty folders.
- Defaults are justified and versioned, such as timeouts, resource requests, and readiness.
- Distinguish **mandatory** (security invariants) from **recommended** (style/architecture).
- Provide an official customization path for workloads that do not fit.
- Templates have owners, support, changelogs, deprecation, and upgrade paths.
- Developers can understand "what was generated" and edit business code normally.
- Do not lock developers into abstractions they cannot debug.

A golden path is a **recommended path**, not a mandate forcing every team onto a single stack. Justified exceptions must be evaluated by cost and risk with clear ownership and governance, avoiding turning unsupported shortcuts into shadow standards.

## 9. Journey of Creating a Self-Service Microservice

A developer wants to create `inventory-reservation-service`:

~~~text
1. Select "New Java HTTP Service" in portal/CLI
                     |
                     v
2. Enter owner, service name, data class, repo access
                     |
                     v
3. Validate naming, permissions, quotas, policy
                     |
                     v
4. Generate repository from versioned template
                     |
                     v
5. Register service catalog + docs + on-call owner
                     |
                     v
6. Provision runtime identity + namespace/config
                     |
                     v
7. Configure CI pipeline, registry, GitOps manifest
                     |
                     v
8. Deploy to development, run smoke/health checks
                     |
                     v
9. Return URL, dashboards, runbook, docs, status
~~~

### Guarantees a Good Workflow Must Uphold

- Every resource has an owner and unique identifier to avoid name collisions.
- If step 7 fails, the workflow can resume or roll back created parts without leaving orphaned permissions or resources.
- Never use shared admin credentials to act under a developer's identity.
- Secrets are created via a secret manager or identity flow, never printed into portal/CI logs.
- Actions produce an audit record: caller, action, approval, generated resource IDs, status.
- Template version and source commit are recorded for future upgrades.
- The system reports **actual status**; never report "success" when the cluster has not deployed or smoke tests have not passed.
- Include timeouts and actionable error messages, such as `QUOTA_EXCEEDED` or `NAME_CONFLICT`.

## 10. Example Service Creation Request Manifest

A self-service API can accept a manifest (illustrative schema, not a required format of a specific tool):

~~~yaml
apiVersion: platform.example/v1
kind: ServiceRequest
metadata:
  name: inventory-reservation
spec:
  ownerTeam: fulfillment
  workloadType: http-api
  runtime: java
  environment: development
  deploymentProfile: standard
  dataClassification: internal
  dependencies:
    - type: postgresql
      tier: small
    - type: messaging
      topic: inventory-reservation-events
  observability:
    tracing: enabled
    alertsProfile: http-standard
  exposure:
    mode: internal
~~~

The platform validates:

1. Does `ownerTeam` exist in the governance system?
2. Does the caller belong to the team and have permission to create resources in this environment?
3. Are `workloadType`/`runtime` in the supported catalog?
4. Do `tier` and quota fit within cost limits?
5. Does data classification allow that region/runtime?
6. Does the service/topic name collide or violate conventions?
7. Is approval required if the target is production or an expensive/sensitive resource?
8. Do dependencies and ownership create invalid dependencies or access permissions?

After validation, the system creates the resources and returns references without embedding credentials in the response. Input must have a schema, type constraints, length limits, and versioning; do not allow users to inject arbitrary Kubernetes YAML with escalated privileges.

## 11. Service Catalog and Discoverability

Beyond creating new ones, developers must also find **existing services** to avoid duplicate builds and know how to integrate.

A service catalog can describe:

- Service ID, display name, domain, and business capability.
- Owner team, contact, on-call, escalation.
- Repository, API documentation, and schema registry references.
- Runtime, deployment environments, maturity/lifecycle.
- Upstream/downstream dependencies and owned data.
- SLO/SLI, dashboards, alerts, runbooks.
- Currently running release and deployment health.
- Data classification, security controls, compliance profile.
- Cost center or cost allocation tags.
- Evidence of which template and version created the service.

### Conceptual Descriptor Example

~~~yaml
service:
  id: order-api
  displayName: Order API
  owner:
    team: commerce-orders
    onCallRef: oncall-commerce-orders
  lifecycle: production
  kind: http-api
  repositoryRef: repo-order-api
  apiRef: openapi-order-v3
  dependencies:
    - inventory-api
    - payment-api
    - orders-db
  operational:
    sloRef: slo-order-api
    dashboardRef: dashboard-order-api
    runbookRef: runbook-order-api
  platform:
    template: java-http-service
    templateVersion: "2.4"
    deploymentProfile: critical
~~~

This is an illustrative descriptor, not YAML specific to Backstage or Kubernetes. For a concrete catalog tool, use its actual versioned schema and identifiers.

### The Catalog Must Have Owners and Stay Up to Date

A catalog created during onboarding and never updated can be harmful: on-call rotations change, endpoints are deprecated, SLOs fall out of sync with the current version. Prefer syncing metadata from repositories, CI/CD, registries, IAM, and monitoring **when the data source is authoritative**, rather than forcing developers to manually enter information that can be automatically collected.

Do not let users arbitrarily edit `ownerTeam` on a production service in the portal to evade accountability; ownership transfers require a verification and handover mechanism.

## 12. Documentation Is Part of the Product Surface

A self-service API lacking examples, limitations, and troubleshooting instructions still generates support tickets. Developer documentation should be organized by **user journey**, not just listing every portal button.

At minimum, each capability should include:

1. **Quickstart:** from zero to a small but working result.
2. **When to use:** usage conditions and supported limits.
3. **Inputs/outputs:** schema, defaults, valid examples.
4. **Security:** identity, permissions, where secrets and data are stored.
5. **Error handling:** failure causes, self-diagnostics, retry/cleanup.
6. **Lifecycle:** version upgrades, deletion, restore, rotation, scaling.
7. **SLO/support:** service status, support channels, and escalation.
8. **Advanced path:** how to bypass or extend the abstraction for valid special cases.
9. **Changelog:** breaking/deprecation changes and migration instructions.

A good quickstart verifies the full journey, not just running a command to create a repo. Developers should see the new service in the catalog, a green build, a health endpoint returning the expected result, and a dashboard appearing.

## 13. Should the Platform Provide an API, CLI, Portal, or All Three?

Shared surfaces do not fully replace each other:

| Surface | Advantages | Limitations |
|---|---|---|
| **Portal** | Easy discovery, aggregates information and status | Can easily turn into complex forms or click-ops |
| **CLI** | Fast in terminal, easy to script | Requires version distribution, docs, credential handling, and error output |
| **API** | Automatable, integrates with IDE/CI/ChatOps | Requires contracts, idempotency, authz, lifecycle, and backward compatibility |
| **GitOps pull request** | Clear review/audit, reconciles desired state | Not always suitable for immediate actions or multi-stage workflows |
| **IDE integration** | Reduces developer context switching | Must align with platform APIs and permissions |

A sensible architecture uses **the same backend workflow and policy** for the portal, CLI, and API. If the portal implements one namespace creation path and the CLI runs a different script, permission rules easily drift.

Example:

~~~text
Portal ----\
CLI --------+--> Self-Service API --> Policy --> Orchestrator --> Resources
CI/GitOps --/                         |
                                      +--> Audit / Status / Events
~~~

The API should support request IDs and idempotency keys for resource-creation operations so network retries do not accidentally create duplicate databases or namespaces.

## 14. Control Plane and Data Plane

A common design mistake is forcing all user requests through the platform portal/backend. We must distinguish:

- **Control plane:** declaring, provisioning, enforcing policy, managing resource lifecycle and status.
- **Data plane:** actual customer requests flowing through microservices, databases, caches, brokers, and the network runtime.

Example:

~~~text
CONTROL PLANE
Portal / API / GitOps -> orchestrator -> K8s API / IAM / DB provisioner
                              |
                              v
                          Desired State

DATA PLANE
Customer -> Gateway -> Order Service -> Database / Broker
~~~

If the portal goes down, production microservices should continue serving by design. A portal outage may slow down creating new services or deploying, but should not inherently take down critical request paths without a specific architectural reason.

The control plane needs HA, backups, and recovery, but with different SLO targets from the data plane. Be especially careful with platform policy proxies or dynamic config sitting on every request; if they fail, they can immediately impact live services.

## 15. Responsibility Boundaries: Platform Team vs. Service Teams

The **"you build it, you run it"** model and platform engineering do not conflict when responsibilities are clearly defined.

| Scope | Platform team | Service team |
|---|---|---|
| Base cluster/runtime | Operate or provide supported capacity contract | Consume within valid profile/quota |
| Service template | Build, version, test, and maintain templates | Select, customize business code, and update service dependencies |
| CI/CD capability | Provide runners, workflow primitives, signing/policy | Own test coverage and service releases |
| Workload identity | Provide trust mechanism, policy, and lifecycle | Declare needed permissions, avoid misusing credentials |
| Database provisioning | Provision/operate infrastructure per profile | Own schema, queries, migrations, and data correctness unless agreed otherwise |
| Observability | Provide pipeline and dashboard/alert templates | Define domain SLIs, observe service, and fix code bugs |
| Platform SLOs | Define availability of provisioning/delivery/runtime capabilities | Define SLOs of APIs/business operations |
| Cost policy | Provide quotas, tagging, dashboards, and budgets | Choose appropriate resources, manage workload cost |
| Incidents | Restore foundational capabilities, coordinate cross-service | Restore service behavior, verify data/side effects |

This table is a sample model. When using managed databases or SaaS, engine/backup responsibilities may lie with the provider; ownership must be documented according to the actual contract, not assumed.

### 15.1. Avoid "Shifting Work" Under the Name of Self-Service

A platform that merely hands a long Terraform file to developers and declares "self-service" may just be pushing infrastructure work onto product teams. A proper golden path reduces decisions unrelated to business logic while still giving service teams visibility and control to troubleshoot failures.

Conversely, if the platform team has to approve every application code change, that is a sign the platform is blocking autonomy. Both sides need to negotiate appropriate autonomy boundaries and guardrails.

## 16. Self-Service Provisioning: A Workflow, Not Just a Button

A resource provisioning workflow typically involves multiple non-atomic steps:

~~~text
Request
  |
  v
Authenticate caller
  |
  v
Authorize scope + apply policy
  |
  v
Reserve name / quota / budget
  |
  v
Create desired state / PR
  |
  v
Provision resource
  |
  v
Verify health + permissions
  |
  v
Register ownership / catalog
  |
  v
Return references & operation status
~~~

Real-world issues:

- API times out, but Terraform already created the resource.
- User clicks "Create" twice.
- Database is created successfully, but permission assignment fails.
- Resource exists, but network routing is not yet configured.
- Overly broad permissions were created and not rolled back when provisioning failed.
- Controller receives a v1 request right as template v2 is upgraded.

Solutions: idempotency keys, operation IDs, durable state machines, reconciliation, deadlines, resource tags, ownership, bounded retries, and cleanup/compensation mechanisms. Never record `SUCCESS` before verifying all postconditions per the contract.

### 16.1. Workflow States

~~~text
REQUESTED -> VALIDATING -> APPROVED? -> PROVISIONING
    |             |             |              |
    |             +-- REJECTED  |              +-- FAILED
    |                           |              |
    +---------------------------+              v
                                          VERIFYING
                                              |
                                  +-----------+----------+
                                  |                      |
                                READY                  DEGRADED
                                  |                      |
                                  v                      v
                              REGISTERED            RECONCILE
~~~

This state machine is illustrative. Failed states must carry a reason code, safe retry capability, or resource cleanup instructions. Users need to view operation history rather than an endless spinner.

## 17. Templates Must Have Tests and a Lifecycle

A service template is a technical dependency, not sample code copied and forgotten.

Example Java HTTP service structure:

~~~text
inventory-reservation/
├── README.md
├── build.gradle
├── settings.gradle
├── src/
│   ├── main/java/.../
│   └── test/java/.../
├── Dockerfile
├── .github/workflows/ci.yml
├── deploy/
│   ├── base/
│   └── overlays/
├── docs/
│   ├── api.md
│   ├── runbook.md
│   └── slo.md
└── catalog/
    └── service.yaml
~~~

A reliable template is typically tested to ensure:

- Scaffolding creates a valid repository with different names/owners.
- The project compiles and unit tests pass.
- Container builds are reproducible and do not run with unnecessary privileges.
- Health/readiness and graceful shutdown work.
- Correlation/trace context and structured logging are configured safely.
- Secrets are absent from code and CI logs.
- Deployments have appropriate labels, resource requests/limits, and rollout policies.
- The pipeline runs both policy checks and workload-specific contract tests.
- Dashboards/alerts have owners and useful default SLIs.
- Documentation and runbook links are not broken.

### Upgrading Templates After Hundreds of Services Have Been Created

A major challenge is **template drift**. When a new template version contains a security fix, you cannot just update the template repository and assume all existing services are patched. You need to:

1. Store template ID/version in the catalog.
2. Know which services still use outdated configurations/pipelines.
3. Prioritize security-critical controls that can be enforced centrally via admission/policy.
4. Provide migration PRs or codemods when code/template updates are required.
5. Maintain a changelog, compatibility window, and deprecation deadline.
6. Measure adoption and migration errors.
7. Inform teams which changes are mandatory and which are optional.

Do not mass-modify hundreds of production repositories without tests, ownership, and rollback; self-service upgrade paths also need controlled rollouts.

## 18. CI/CD as a Platform Capability

A golden path can provide a standard pipeline:

~~~text
Pull Request
  -> lint + compile + unit tests
  -> static analysis + secret scan
  -> contract tests
  -> build artifact
  -> SBOM / provenance / signature per policy
  -> integration smoke tests
  -> deploy development
  -> staging verification
  -> production progressive rollout
  -> SLO/business gates
  -> release record
~~~

The platform team can provide reusable workflows, runner pools, artifact registries, identity federation, and deployment controllers. Service teams own domain test cases, consumer compatibility, and release decisions within policy.

### Key Points

- **Build once, promote the same artifact.** Use immutable image digests.
- **Do not grant production admin credentials to build jobs** if the job only needs to compile.
- **Separate deploy identity from runtime identity.** CI holds permissions scoped to the target environment.
- **Enforce concurrency control.** Two rollouts must not overwrite each other on the same service.
- **Support rollback/abort.** "Deploy successful" is only one step; it does not prove business flows work.
- **Do not bypass policy for speed.** Emergency paths need an owner, evidence, and audit.
- **Keep an escape hatch.** For specialized workloads, allow controlled pipeline extensions.

The platform should provide **delivery capabilities** (deploy/rollback/observe), not just a sample CI YAML file.

## 19. Guardrails: Autonomy Within Governed Boundaries

Putting every decision behind manual approval slows delivery. Giving every developer admin access to every resource creates massive risk. Guardrails are rules embedded into workflows and runtimes.

Guardrail categories:

| Category | Examples |
|---|---|
| **Identity & access** | Caller belongs to owner team; dedicated workload identity; least-privilege roles |
| **Security** | Trusted image sources, non-root, TLS, secret manager, admission policy |
| **Reliability** | Health checks, resource requests, rollout budgets, SLOs/alerts |
| **Cost** | Namespace quotas, database tier allowlist, budget tags, idle cleanup |
| **Data** | Region per classification, encryption, backup, retention, access audit |
| **Networking** | Approved ingress, egress destinations, DNS, service-to-service policies |
| **Compliance** | Approvals for sensitive data, change records, and evidence |
| **Lifecycle** | Mandatory owner, expiry for previews, deprecation policy, and cleanup |

Governed self-service means valid requests **pass quickly**, invalid requests **fail early with clear reasons**, and exception requests **go through an accountable process**.

### 19.1. Policy-as-Code

Rules can be checked in CI, admission controllers, or workflow APIs. Conceptual policy example:

~~~text
IF environment = production:
    REQUIRE service_owner
    REQUIRE approved_image_digest
    REQUIRE workload_identity
    REQUIRE readiness_probe
    REQUIRE resource_requests
    REQUIRE telemetry_profile
    REQUIRE deployment_gate_policy

IF data_classification = restricted:
    REQUIRE approved_region
    REQUIRE encryption_profile
    REQUIRE security_approval
    DENY public_ingress_unless_exception

IF requested_database_tier > team_quota:
    HOLD for budget review

IF wildcard_cluster_permissions requested:
    DENY unless formally approved exception
~~~

This is pseudocode, not actual OPA/Rego or policy engine syntax. Conditions must be tested against both valid and intentionally violating manifests, with policy versioning and audit trails.

## 20. Avoid "Security by Ticket"

Suppose a developer wants a service to read an object in storage. A high-friction approach:

~~~text
Developer -> ticket -> platform operator
          -> cloud console -> shared service key
          -> send key over chat -> developer configures it
~~~

A governed self-service approach:

~~~text
Developer -> self-service request
          -> verify team/environment/data scope
          -> apply IAM permission template
          -> bind workload identity
          -> return resource reference
          -> log audit and policy version
~~~

Focus on **granted permissions**, not issuing long-lived access keys to every Pod. If the cloud supports OIDC/workload identity, use short-lived tokens with appropriate audience/subject/scope. Do not assume a Kubernetes ServiceAccount automatically carries cloud IAM permissions without configuring a trust policy.

A platform team should work with Security to **standardize what can be automated**, rather than funneling every request through someone with root privileges.

## 21. Secrets and Configuration as Self-Service

A workload may need a DB credential, API token, certificate, or signing key. The golden path should:

1. Classify values to provision as secret or non-secret.
2. Choose the mechanism: secret manager, workload identity, managed identity, or Kubernetes Secret per policy.
3. Grant permissions scoped to the exact workload/environment.
4. Keep secrets out of Git, build logs, and portal responses.
5. Design rotation, expiry, revocation, and audit.
6. Allow developers to view **status/reference/version** without exposing the raw value.
7. Provide troubleshooting guides for missing keys, IAM denials, and token refresh failures.
8. Verify that secrets do not leak into logs, traces, or baggage.

Self-service does not mean the portal displays raw production secrets. A user allowed to deploy does not necessarily have permission to read credentials. Use separation of duties so the config author, permission granter, and runtime identity do not automatically share identical privileges.

### 21.1. Difference Between Env Vars and Volumes

Kubernetes Secrets injected as environment variables do not automatically update inside a running process when the object changes; Pods typically need a rollout/restart. Mounted Secret/ConfigMap volumes can receive eventual updates, though the application must reload them, and `subPath` mounts are an exception. The platform must provide an appropriate rotation workflow rather than claiming "the secret manager was updated" means all apps immediately use the new credential.

## 22. Built-in Observability from Day One

If a service is scaffolded without health checks, dashboards, and tracing, teams end up adding them after an incident. The platform can provide defaults:

- Runtime-specific OpenTelemetry instrumentation/profile.
- Structured logging with trace correlation and redaction.
- HTTP/gRPC/message processing and resource saturation metrics.
- Base dashboards broken down by service/version/environment.
- Alert rules using SLOs and dependency health.
- Runbook templates and links in the service catalog.
- Release/config annotations on dashboards.
- Per-team log/trace access workflows with RBAC.
- Retention and sampling policies per data classification.

However, the platform cannot automatically know the business correctness of every service. Service teams must define signals such as **orders completed, payments reconciled, inventory reservations valid** and the SLO targets for the flows they own.

### 22.1. Avoid "Pretty" Metrics That Don't Help Operations

A green CPU dashboard does not prove checkout works. You must also measure:

~~~text
HTTP success ratio
p95/p99 latency
dependency timeout/error rate
queue lag / consumer processing latency
business completion ratio
data integrity / idempotency failures
deployment health by version
~~~

The platform provides instrumentation and query mechanisms; service teams provide business-specific definitions and handle degradations. Metadata labels must not contain user IDs, emails, raw URLs, or secrets.

## 23. Platform Product SLOs

If the self-service API to create a database fails during work hours, many teams can be blocked. The platform itself is an operational product and requires SLOs.

Example indicators:

| Capability | Illustrative SLI |
|---|---|
| Service provisioning | Percentage of valid requests completed within deadline |
| Deployment controller | Percentage of valid deploy operations handled properly |
| Artifact registry | Read/write availability and latency |
| Secrets integration | Success rate of credential issuance/refresh |
| Developer portal | Availability and response time of critical workflows |
| Policy evaluation | Accuracy/completeness of decisions and latency |
| Catalog | Metadata freshness, percentage of services with valid owners |
| Documentation | Percentage of quickstarts passing in a verification environment |
| Support | Time to first meaningful response, resolution time by priority |

Targets do not need to match business service SLOs. For example, a portal being unavailable for 5 minutes might not halt production checkout, but it delays incident recovery if the portal is the only way to trigger a rollback.

### Decoupling the Control Plane and Runtime Dependencies

A good principle is that runtime services do not synchronously depend on the portal for every request. If the platform control plane is temporarily unavailable, already-deployed services should keep serving where possible; there must also be an audited break-glass path to recover services if the primary control plane fails.

## 24. Day-2 Operations: The Platform Doesn't End at "Create"

Initializing a service is only a tiny part of its lifecycle. The platform must handle or support:

- Upgrading runtimes and dependencies.
- Changing per-environment configuration.
- Rotating secrets/certificates.
- Scaling replicas and resource limits.
- Creating read-only database replicas or changing storage tiers.
- Adding topics/queues, permissions, or endpoints.
- Toggling feature flags, canary rollouts, and rollbacks.
- Debugging readiness, image pull, DNS, IAM, and connection pool errors.
- Upgrading Kubernetes clusters, API deprecations, and runtime images.
- Backup restores, failovers, and disaster recovery drills.
- Transferring a service to another owner team.
- Sunsetting/decommissioning services and data.
- Viewing costs, quotas, risks, and compliance status.

If the portal only has a "Create Service" button while every subsequent change requires a ticket, the bulk of the burden remains.

### 24.1. An Illustrative Day-2 Menu

~~~text
My Services
  └── order-api
      ├── Deploy revision
      ├── Rollback revision
      ├── Adjust autoscaling profile
      ├── Request database tier change
      ├── Rotate secret reference
      ├── View SLO / dashboard / traces
      ├── View dependency graph
      ├── Start approved incident runbook
      ├── Manage on-call / ownership
      └── Request decommission
~~~

Not every operation should be fully automatic. For example, deleting a production database may require a backup, data owner confirmation, and multi-step approval. What matters is that the workflow is transparent, stateful, and free from unstructured communication.

## 25. Building Service Profiles Instead of Endless Low-Level Flags

Developers should not have to toggle every low-level infrastructure flag when common needs can be packaged. You can provide **profiles**:

| Profile | Description | Suggested defaults |
|---|---|---|
| `development-small` | Experimentation, limited resources | Small quota, preview TTL, short log retention |
| `standard-http` | Normal API | Readiness, autoscaling, basic SLO, default rollout |
| `critical-http` | Critical business flow | Redundancy, stricter rollback policy, enhanced SLO/alerts |
| `event-consumer` | Asynchronous worker | Retry budget, idempotency, DLQ, queue lag SLI |
| `scheduled-job` | Batch/cron | Concurrency policy, retry, result retention, timeout |
| `sensitive-data` | Handles sensitive data | Region restrictions, encryption, strict access, audit |

A profile must explain **the tradeoffs**: `critical-http` may increase costs due to multiple replicas/zones, while providing fault tolerance and suitable SLOs. A profile is not a guarantee that an application can survive every failure; code, dependencies, and data design still matter.

Do not hand users 80 raw Kubernetes flags and call it "simple self-service". For advanced use cases, provide a formal, governed **escape hatch** rather than hiding all details.

## 26. The Platform and Microservice Boundaries

A platform can provide common libraries/client SDKs and service templates, but must not create a **distributed monolith** by forcing every microservice onto a single shared data model or release schedule.

Principles:

- Shared libraries should focus on cross-cutting concerns like tracing, auth clients, and config validation; avoid embedding business domain logic across teams.
- Libraries have semantic versioning and migration paths; avoid breaking changes that force all services to deploy simultaneously.
- The service catalog must not turn into a mechanism for direct database sharing.
- Templates support REST, gRPC, or messaging, while consumer/provider contracts remain owned by service teams.
- Shared gateway/mesh policies do not replace application-level authorization.
- Avoid runtime coupling via a platform API placed on every request path unnecessarily.
- The platform provides deployment and operational tooling, not ownership of every business schema.

The goal of microservices is an appropriate degree of independent development and release. The platform standardizes **how services are operated** while respecting **business boundaries**.

## 27. Build, Buy, or Integrate Decisions

Not every organization should build its own portal, secret manager, CI system, service mesh, and observability stack from scratch.

### Considerations Before Building Custom

1. Does that capability create a differentiating advantage for the organization?
2. Do existing solutions meet security/scale/compliance requirements?
3. Can a managed service be used with acceptable SLAs and integration capabilities?
4. What is the 3–5 year cost of maintenance, upgrades, on-call, and deprecation?
5. Which features do developers actually use versus merely wish for?
6. Is there sufficient product management and UX capacity for internal users?
7. What data/permissions will flow through a new vendor?
8. What is the exit strategy if requirements change?

**Integration** is often the pragmatic path: use off-the-shelf tools for infrastructure primitives, then build the workflow/contract layer and consistent internal experience on top. Whether using Backstage, a homegrown portal, or a CLI, you must own the product contract and lifecycle—not just configure a tool.

### Ecosystem Examples

- Backstage or an equivalent service catalog for discovery/scaffolding.
- Terraform/OpenTofu or an infrastructure provisioning API for resources.
- Kubernetes with controllers/GitOps for runtime and desired state.
- CI system with reusable pipelines and artifact registry.
- Secret manager/workload identity for credentials.
- OpenTelemetry and metrics/logs/traces backends for observability.
- OPA/Gatekeeper/Kyverno or an equivalent policy engine for admission/policy.

Tool names are examples of capability categories, not a requirement to install all of them. Fit depends on stack, versions, existing systems, and operational capacity.

## 28. Example: Policy and Provisioning for a Namespace

A namespace creation request might include owner team, environment, and quota profile. The platform can generate manifests from the profile instead of letting the caller declare arbitrary values.

Example Kubernetes ResourceQuota (illustrative parameters):

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-standard-quota
  namespace: team-fulfillment-dev
spec:
  hard:
    requests.cpu: "4"
    requests.memory: "8Gi"
    limits.memory: "16Gi"
    pods: "30"
    services: "10"
~~~

Example ServiceAccount that does not need to call the Kubernetes API:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: inventory-reservation
  namespace: team-fulfillment-dev
automountServiceAccountToken: false
~~~

These manifests illustrate only part of a setup; real environments may require LimitRange, Pod Security admission, NetworkPolicy, registry, storage, and separate workload identity. **Never grant `cluster-admin` by default just because a developer created a namespace.** Developer permissions, deploy identity, and runtime identity must be separated.

If a workload needs a cloud resource, the platform workflow creates an IAM binding per policy and returns a reference—never printing raw cloud credentials in tickets or logs.

## 29. The Service Catalog Is Not the Single Source of Truth for Everything

A platform has multiple systems holding authoritative truth:

| Data type | Typical authoritative source |
|---|---|
| Source code | Git repository |
| Artifact bytes/digest | Artifact registry |
| Desired deployment state | GitOps/config repository or release controller |
| Runtime Pods/health | Kubernetes API/runtime |
| Service owner | Verified ownership registry |
| On-call schedule | On-call system |
| Cloud IAM bindings | Cloud IAM/control plane |
| Secrets | Secret manager |
| API schema | Versioned API registry or repository |
| SLI/SLO measurements | Monitoring system |
| Cost data | Billing/cost platform |
| Catalog display | Aggregated references/metadata from the sources above |

The portal may show "Service Healthy", but if data comes from a stale cache, the status can be wrong. Display timestamps/freshness, link to the source, and distinguish desired from actual state. Do not allow manual editing of a field reflecting runtime state without reconciling from an authoritative source.

## 30. Team-Based Access and Personnel Lifecycle

Developer self-service is only sound if identities and ownership are trustworthy. IAM processes must support:

- New team joiners receiving appropriate role-based permissions.
- Team transfers losing old production permissions.
- Departing personnel having permissions and tokens revoked.
- Bot/service accounts not tied to personal emails.
- Temporary elevated access with approval, time-to-live, and audit.
- Verified team owners rather than free-text strings granting access.
- Separation of telemetry/production data read permissions from deploy permissions when needed.
- Namespace/region/tenant isolation enforced in the backend, not just in the portal UI.

A portal merely hiding a "Delete DB" button is not authorization. Backend APIs and policy engines must verify callers even when requests arrive via CLI or direct API calls.

## 31. Governing Exceptions Without Breaking Self-Service

There are cases where a team needs an unsupported database type, special network egress, or a new runtime. The platform should provide an **exception workflow**:

1. The user explains the need and why current profiles are insufficient.
2. The system identifies affected policies, resource scope, and risk level.
3. An authorized reviewer evaluates alternatives and compensating controls.
4. Approval is time-bound and versioned; no anonymous "permanent bypass".
5. The platform issues specific references/permissions, not cluster-wide roles.
6. Decisions are logged and tracked for expiry/review.
7. If an exception becomes common, add it to the roadmap of officially supported capabilities.
8. When the exception is no longer needed, revoke permissions/resources.

An **escape hatch** does not mean letting users inject admin-privileged shell commands into workflows. It is a governed path for handling justified special requirements.

## 32. Cost and Capacity in Self-Service

If every developer can click to create unlimited databases, self-service can rapidly inflate costs and exhaust resources. Controls needed:

- Quotas per team/environment.
- Tiers and sizing profiles per use case.
- Budget ownership/cost center tags.
- Preview environment TTLs and idle cleanup.
- Notifications when approaching quota.
- Metrics-based rightsizing recommendations.
- Evidence-backed quota increase request workflows.
- Separating production reserved capacity from ephemeral capacity.
- Cost reporting per service/team with reliable allocation ratios.

Never let cost guardrails automatically delete unverified production resources just because measured activity looks low. Decommissioning must account for data retention, ownership, and recovery.

### 32.1. Preview Environment Example

A preview environment might look like:

~~~text
Request: PR #1842
Owner: fulfillment
TTL: 48 hours after last activity per policy
Resources: app container + fake/test database
Access: team only
Data: synthetic only
Network: no connection to production
Cleanup: event-driven + scheduled reconciliation
~~~

The cleanup process should issue warnings and allow exception policies when an environment must be kept for testing, while deleting secrets/roles/network resources and test data upon expiration.

## 33. Improving Developer Experience by Journey

Pick a specific journey rather than measuring "overall satisfaction" and guessing the cause.

Example service creation journey:

~~~text
Developer starts
   |
   | Find docs/template
   v
Select a supported workload
   |
   | Have permissions? policy clear?
   v
Create repository & resources
   |
   | Did workflow succeed?
   v
Commit first change
   |
   | Did CI run?
   v
Deploy to development
   |
   | Endpoint available?
   v
Find logs, metrics, traces
   |
   | Able to self-debug?
   v
First meaningful change delivered
~~~

Measure at each segment: wait time, manual steps, failure rate, ticket count, resolution time, and how well developers self-resolve errors. When users get blocked, observe **where they stop**, instead of adding generic instructions to the homepage.

### The Goal Is Flow, Not Just Automation

Automating the wrong step can make mistakes happen faster. A good platform feature clarifies **the right workflow**, reduces arbitrary decisions, and returns actionable errors. Do not optimize namespace creation time if finding the owner and fixing permissions still takes far longer.

## 34. Metrics for Measuring Platform Team Effectiveness

Do not evaluate a platform solely by the number of API endpoints or lines of Terraform written. Use a set of metrics reflecting users, operations, and cost:

| Category | Suggested metric | Interpretation |
|---|---|---|
| **Adoption** | % of services/teams using golden paths | High is good only if workflows are genuinely useful, not unreasonably forced |
| **Time-to-value** | Time to first successful deploy | Measured from workflow start until the service is operational |
| **Self-service success** | % of provisioning without human intervention | Distinguish caller errors from platform failures |
| **Friction** | Tickets per 100 provisioning operations | Track real problem categories, not reducing tickets by hiding support |
| **Delivery** | Lead time for changes, deployment frequency | Can reference DORA; do not force meaningless deploys |
| **Reliability** | Change failure rate, recovery time, platform SLOs | Consider both service impact and maturity |
| **Security** | Compliance coverage, policy violations, secret exposure | Focus on control quality, not alert volume alone |
| **Cost** | Cost per workload/profile, idle resources | Requires shared allocation conventions |
| **Experience** | Developer satisfaction, perceived friction, docs usefulness | Combine surveys with actual behavior |
| **Support** | First response/resolution time, recurring issues | Track root causes to reduce repeat tickets |

### 34.1. Measure with Context

If deployment frequency increases while change failure rate spikes, the platform is not necessarily better. If tickets drop because users gave up or moved to unsupported self-managed infrastructure, the metric is misleading. Combine quantitative metrics with interviews.

Never use commit counts or portal clicks to measure individual productivity. Platform metrics should serve system and workflow improvement, avoiding incentives to game metrics.

## 35. Example First-Quarter Target Table

A hypothetical roadmap after discovery:

| Goal | Hypothetical baseline | Illustrative target | Verification method |
|---|---:|---:|---|
| Create HTTP service and deploy to dev | 2 days | Under 60 minutes | E2E user journey test with new developer |
| Database provisioning ops requiring tickets | 85% | Under 20% | Workflow telemetry + ticket taxonomy |
| Services with valid owner/on-call | 55% | Over 90% | Catalog cross-checked against ownership system |
| New services with tracing and alert profile | 40% | Over 90% | Runtime inventory + dashboard availability |
| Provisioning success rate | 82% | Over 98% | Operation status, excluding invalid requests |
| Preview envs exceeding TTL | 30% | Under 5% | Resource inventory and cleanup evidence |

All numbers in this table are **examples to illustrate target setting**, not universal benchmarks or real results. Before applying, define the baseline, time window, valid request types, and measurability. A small team may prioritize one journey rather than chasing every metric at once.

## 36. How to Organize the Platform Backlog

A platform backlog is not just "upgrade Kubernetes" or "migrate to tool X". Categorize by outcomes:

- **Onboarding:** new developers cannot create services quickly.
- **Delivery:** duplicated pipelines, hard rollbacks, opaque deploy blocks.
- **Provisioning:** too many tickets for databases, topics, namespaces.
- **Reliability:** runtime/CI/secrets integrations lack SLOs and runbooks.
- **Security:** overly broad IAM, manual secret rotation, policy drift.
- **Discoverability:** unknown service owners/dependencies/APIs.
- **Cost:** uncleaned preview environments, poor sizing.
- **Migration:** outdated templates/libraries hard to upgrade, uneven compliance controls.

Each item should specify: user, problem, impact, evidence, approach, success metric, risk, and owner.

### How to Prioritize

A pragmatic approach:

1. Pick friction points recurring across many teams.
2. Estimate the cost of continuing manual work.
3. Prioritize high-impact security/reliability fixes.
4. Weigh integration effort against long-term operational cost.
5. Test a small solution with a pilot group before expanding.
6. Measure adoption, errors, and journey changes after release.

Do not build a feature just because it appears in another IDP product demo. A workflow that debugs deployment failures is often worth more than a fancy catalog dashboard if users currently spend hours figuring out why deploys fail.

## 37. Phased Growth Roadmap

### Phase 1 — Identify Problems and Select a Pilot

Interview service teams, sample onboarding flows, and analyze support tickets and deployment incidents. Choose 1–2 high-frequency journeys such as creating a Java HTTP service or requesting a staging database. Define owners, scope, and metrics.

### Phase 2 — Standardize Primitives

Create reusable CI workflows, container base images, service identities, Kubernetes profiles, secrets integration, and observability conventions. Document contracts, limits, and upgrade policies.

### Phase 3 — Package Self-Service

Provide API/CLI/portal templates with orchestration, idempotency, permissions, status, retries, audit, and documentation. Run pilots with real teams.

### Phase 4 — Operate Like a Product

Establish platform SLOs, support, roadmap, feedback loops, versioned APIs, deprecation, and incident resolution processes. Measure change failure and time-to-value, not just resource counts.

### Phase 5 — Expand Safely

Add workload types, day-2 workflows, production profiles, policy-as-code, cost visibility, and cross-service discoverability. Expand based on evidence of demand and adoption.

### Phase 6 — Reduce Legacy and Drift

Version templates, inventory legacy services, provide migration paths, enforce policies, and clean up unused resources/credentials. Do not force all teams to migrate in one day if migration carries downtime/data incompatibility risks.

## 38. Migrating from a Manual Ticket Model

Organizations often see requests like:

~~~text
Ticket: "Create namespace"
Ticket: "Create staging database"
Ticket: "Add role for service"
Ticket: "Deploy to dev"
Ticket: "Configure dashboard"
Ticket: "Rotate API key"
~~~

Transition carefully:

1. Analyze ticket volume, operation types, and root causes.
2. Define standardized workflows for stable requirements.
3. Move provisioning to declarative/reconciled state where appropriate.
4. Establish inventory and ownership for existing resources.
5. Automate permissions for allowed requests; route exceptions through approval.
6. Run in parallel within bounds and monitor divergence between old and new paths.
7. Provide migration support for teams with specialized configs.
8. Deprecate manual processes only after the new path is reliable and has recovery mechanisms.
9. After deprecation, block unsupported bypasses via policy/audit.
10. Review remaining tickets to add capabilities rather than maintaining a permanent helpdesk.

Do not accidentally migrate production resources or change existing identities without understanding runtime impact. Schema/data/secret changes require dedicated transition and rollback/roll-forward paths.

## 39. Self-Service and Data/Stateful Resources

Creating a stateless HTTP service is usually easier than managing a database, broker, or storage. For stateful capabilities, self-service needs more information:

- Data classification, retention, and residency.
- Availability/replication tier.
- Backup, restore, and recovery objectives.
- Database schema ownership and migration rules.
- Encryption and key management.
- Access control via workload identity, not shared admin credentials.
- Network scope and auditing.
- Sizing, quota, and cost.
- Deletion grace period and pre-deletion recovery.
- Resource state when provisioning, failover, or backup fails.

A "Create database" button should not dump a root password into the browser and call it done. It is better to provision the resource with policy, issue identity/credentials via a secret manager, and return a connection reference; the service owner manages schemas and access within granted scope.

### 39.1. Stateful Resource Deletion Workflow

~~~text
Request delete
   |
   v
Verify owner + scope + approval
   |
   v
Check consumers and active workloads
   |
   v
Validate retention / backup / legal hold
   |
   v
Quiesce traffic and disable new writes
   |
   v
Create/verify final snapshot if required
   |
   v
Deprovision with audit
   |
   v
Revoke credentials, DNS, policies
   |
   v
Verify cleanup and record outcome
~~~

A resource's existence can carry data obligations longer than an application's lifecycle. Never auto-delete a production DB just because a service catalog entry was removed.

## 40. Platform and Reliability: Operating During an Incident

When an incident occurs, roles are usually split:

~~~text
Service team on-call:
  Detect service SLO regression
  Diagnose business/app dependency
  Mitigate feature, retries, traffic

Platform on-call:
  Diagnose shared runtime/control plane
  Restore cluster/network/registry/secrets
  Support deploy/rollback tooling

Incident commander:
  Coordinate severity, ownership, communication
  Decide cross-team mitigation
~~~

If cluster DNS fails, the platform team may lead mitigation. If Order Service emits duplicate events due to business code, the service team leads while the platform supports broker observability. If shared CI/CD cannot deploy a hotfix, the platform becomes a critical dependency for incident recovery.

Requirements:

- Platform status page and incident severity levels.
- Runbooks for cluster, registry, GitOps, IAM, secret manager, and portal failures.
- Audited manual/break-glass rollback paths when the control plane is down.
- Capacity and failure-domain isolation.
- DR exercises and backup/restore for metadata/catalog/workflow state.
- Clear escalation between service owners and the platform.
- SLO/error budget targets per capability.

**Do not make the platform a single point of failure in the data plane** just for portal uniformity.

## 41. Testing Platform Workflows

A new platform feature must be tested from the API down to real resources, not just UI tests.

### 41.1. Happy Path

- A developer on the right team creates a service from a template.
- Repository and pipeline are valid, build passes.
- Workload deploys to permitted environments.
- Secrets/identities are provisioned properly.
- Service has a catalog owner and documentation.
- Readiness endpoint and dashboards work.
- Operation status transitions to READY only when postconditions are actually verified.

### 41.2. Failure Paths

- Duplicate service name: request rejected with clear error code.
- Quota exceeded: no partial resources left behind.
- Caller from team A cannot create resources for team B.
- Development caller cannot self-provision high-privilege production resources.
- Provisioner times out after creating DB: retry does not create a second DB.
- Policy engine unavailable: sensitive actions are not bypassed.
- Secret manager fails: workflow responds properly and does not log secret values.
- GitOps applies successfully but Pods are not Ready: do not report READY.
- User closes tab mid-workflow: operation continues or cleans up per policy.
- Parallel requests with the same name: one canonical outcome, no race creating two resources.
- New template incompatible with old pipeline: versioning/migration policy functions properly.

### 41.3. Day-2 Tests

- Upgrading config revisions performs rollout/validation.
- Secret rotation does not disconnect all Pods simultaneously.
- Rollback returns the service to an acceptable state.
- Deleting a preview environment revokes resources/roles properly.
- Test database restore from backup yields readable data.
- Policy upgrade blocks invalid manifests without breaking valid workloads.
- Catalog owner transfer is audited and propagates to on-call/permissions.

## 42. Security Testing of the Self-Service API

The platform often holds privileges to create/modify many resources, making its API a sensitive attack surface.

Verify:

- Caller authentication and authorization on the **backend** for every endpoint.
- Tenant/team/environment scope does not blindly trust client-supplied values.
- Input schema and naming validation to prevent path/command/template injection.
- Do not let users supply raw shell scripts with platform-admin privileges without sandboxing/policy.
- Never expose raw secrets/tokens in responses, errors, logs, or traces.
- Workflows do not share one long-lived admin token across all tasks when scoped identities can be used.
- Resource labels/tags and ownership cannot be altered by callers to hijack other resources.
- Rate limits, quotas, and concurrency limits mitigate abuse.
- Sensitive actions require approval, expiring privileges, and auditing.
- Supply-chain controls for templates, plugins, and third-party actions.
- Logs/audit include eventId, actor, target, and policy version without leaking unnecessary PII.
- Race conditions between policy evaluation and provisioning are handled via reconciliation or re-verification where appropriate.

Maintain a threat model for control plane compromise: impact could span entire clusters/clouds. Self-service platforms must limit blast radius through privilege and environment separation.

## 43. Common Operational Scenarios

### 43.1. Developer Creates a Service That Fails to Deploy

Symptom: portal reports SUCCESS, CI is green, but Pod is in `ImagePullBackOff`.

Analysis: the workflow must distinguish **repository created**, **artifact built**, **deployment applied**, and **runtime ready**. Check registry permissions/image digest, imagePullSecret, or registry identity. Do not report a service as active when runtime is not Ready.

Improvement: operation state includes a deploy verification step, diagnostic links, and clear remediation.

### 43.2. Database Creation Command Times Out

Symptom: request loses connection; user clicks again and creates two databases.

Analysis: provisioning lacks idempotency and an operation ID. The backend must persist requests with a unique resource key, return existing state on retry, and clean up on partial failure.

Improvement: idempotency keys, durable workflow state, unique constraints, and a reconciler.

### 43.3. Self-Service IAM Grants Overly Broad Permissions

Symptom: a runtime service can read another team's secrets.

Analysis: permissions were granted with wildcards, lacked tenant isolation, or the caller could select a high-privilege ServiceAccount. Cannot be solved merely by hiding portal buttons.

Improvement: scoped IAM/RBAC, backend policy, admission checks, and denied-access tests.

### 43.4. New Template Version Breaks Older Services

Symptom: upgrading a shared library or pipeline breaks builds across many teams.

Analysis: templates and reusable workflows are versioned products. Breaking changes require a compatibility window, migration guide, and pilot.

Improvement: semantic/versioned contracts, compatibility tests, deprecation notices, and prioritized patching.

### 43.5. Catalog Shows the Wrong Owner Team

Symptom: incidents page the wrong on-call rotation; nobody takes ownership.

Analysis: manually entered metadata went stale. The catalog needs valid owner policies and synchronization with identity/on-call systems.

Improvement: drift detection, owner verification, and a service handover workflow.

### 43.6. Portal Outage Blocks Rollback

Symptom: a production service is failing, but the rollout control portal is unavailable.

Analysis: over-reliance on a single control plane. An audited, protected break-glass path is needed, with runbooks and a source of truth not solely dependent on the UI.

Improvement: independent traffic/rollout control at the runtime layer or fallback CLI/API, rehearsed and audited.

## 44. Common Mistakes

1. **Building a portal before understanding needs:** lots of pages, yet developers still file tickets for key tasks.
2. **Self-service that is really just a ticket form:** lacks orchestration, status, retries, and cleanup.
3. **Conflating platform and service ownership:** unclear who owns code/data during incidents.
4. **Forcing every service onto one stack:** blocks specialized use cases and breeds unmanaged escape hatches.
5. **Creating templates and abandoning maintenance:** drift and security fixes never reach older services.
6. **Unversioned APIs/workflows:** platform updates break integrations.
7. **Shared admin permissions:** one vulnerability creates an org-wide blast radius.
8. **Relying on UI for access control:** API/CLI bypasses hidden buttons.
9. **Not verifying runtime state:** reporting resources READY prematurely.
10. **Missing idempotency:** retries create duplicate resources.
11. **No cleanup:** preview DBs/namespaces/permissions linger forever.
12. **Unbounded resource creation without quotas:** costs and cluster saturation spike.
13. **Measuring only click counts:** unaware whether developers can actually ship services.
14. **Pushing operations onto developers without tooling:** increases cognitive load instead of reducing it.
15. **Routing every request through manual approval:** platform becomes a bottleneck.
16. **No valid exception mechanism:** teams build shadow infrastructure.
17. **Missing docs/supported versions:** repetitive support tickets.
18. **Unreliable catalog ownership:** incident escalation fails.
19. **Placing the platform in critical request paths unnecessarily:** portal downtime causes service outages.
20. **No recovery path when the platform fails:** cannot deploy hotfixes during incidents.
21. **Returning raw secrets in portal responses:** creates sensitive data leaks.
22. **Ignoring platform operational costs:** building many controllers without on-call or lifecycle plans.
23. **Assuming compliance is automatically true because manifests pass:** runtime checks and audit evidence are still required.
24. **Equating DevOps with a ticket-taking team:** loses autonomy and shared responsibility.

## 45. Checklist for Building a Self-Service Capability

- [ ] Clear target users and user journeys.
- [ ] Problems verified with evidence, not assumptions.
- [ ] Input/output schemas and error codes are versioned.
- [ ] End-to-end workflow with operation IDs and real status.
- [ ] Callers authenticated and backend enforces team/environment authorization.
- [ ] Policies/quotas/approvals enforced as guardrails.
- [ ] Secrets and identities provisioned with least privilege.
- [ ] Safe retries, idempotency, and partial-failure cleanup.
- [ ] Resources have owners, catalog entries, and lifecycle metadata.
- [ ] CI/CD, deployment, health, and observability configured.
- [ ] Dashboards, documentation, runbooks, and support paths exist.
- [ ] SLOs defined for the capability/platform API.
- [ ] Happy path, failure path, and security-denied tests exist.
- [ ] Audit logging for sensitive actions and resource changes.
- [ ] Retention, backup, restore/decommission defined for stateful resources.
- [ ] Version upgrade/migration/deprecation plan exists.
- [ ] Measure adoption, lead time, friction, cost, reliability, and experience.
- [ ] Pilot, feedback loop, and formal exception path in place.

## 46. Case Study Exercise: Platform for 30 Microservice Teams

An organization has:

~~~text
30 development teams
200 microservices
3 Kubernetes clusters (dev/staging/prod)
Multiple PostgreSQL databases
Managed message broker
Cloud secret manager
Repository-specific custom CI pipelines
Average 120 infrastructure tickets per month
~~~

Problems:

- Creating a new service takes 3 days.
- Every team has different Dockerfiles, tracing, and health probes.
- Creating a staging database requires waiting for an admin.
- On-call teams struggle to find owners for 40 legacy services.
- Many preview environments keep running after PRs close.
- Several services use long-lived cloud access keys in environment variables.
- Security wants control over production changes without manually approving every deployment.

### Questions

1. Which two user journeys would you select for the platform MVP, and why?
2. How would you split responsibilities among the platform team, service teams, SRE, and security?
3. What artifacts/metadata should a Java HTTP Service golden path generate?
4. Design a staging database creation workflow with inputs, policies, outputs, and retry semantics.
5. How can accurate owners/on-call data be attached to the catalog without relying forever on manual entry?
6. How would you replace long-lived cloud keys with governed workload identities?
7. Present a policy for safe production deployments without putting every change through manual approval.
8. Which metrics should be tracked in the first quarter to confirm the platform genuinely helps developers?
9. When the portal is down and Order Service needs a rollback, what path should exist?
10. How do you migrate legacy services without causing mass breaking changes?

### Implementation Hints

**MVP:** Choose the new service golden path and self-service staging PostgreSQL provisioning, as both are high-frequency and directly cut tickets. Owner/catalog/tracing/CI can be included in the golden path early without building all day-2 features at once.

**Pragmatic RACI:** Platform owns provisioning workflows, CI primitives, runtime profiles, and policy implementation; service teams own domain code, service SLOs, data schemas, and business correctness; SRE co-designs reliability; Security defines trust/policies and audits access.

**Golden path:** repository, code skeleton, tests, container build, CI, deployment manifests, ServiceAccount, minimal RBAC, config schema, dashboard, tracing, runbook, and catalog metadata.

**Database workflow:** owner/environment/tier/data class → validate scope/quota → create desired state → provision → verify network/identity/backup → return reference/status. Retry with idempotency key, never send raw passwords.

**Ownership:** link the catalog to team directories and on-call schedules, reject empty or non-existent owners, and establish audited ownership transfers.

**Cloud identities:** use federation/workload identity and policies granting read access only to needed resources, replacing keys via a verified rollout; never swap production credentials abruptly.

**Production delivery:** immutable artifact builds, CI checks, canary/feature flags, SLO gates, rollback, and risk-based approvals.

**Metrics:** time to first deploy, self-service completion, tickets requiring human intervention, template adoption, provisioning SLOs, change failure, satisfaction, and cost.

**Portal outage:** controllers and runbooks to manage traffic/rollback independent of the UI, with audited break-glass permissions.

**Migration:** by profile/version, pilot, generated PRs/codemods, backward-compatible defaults, deprecation schedules, and per-team verification.

## 47. Hands-on Exercise: Designing a Preview Environment Workflow

Requirement: A developer opens a PR for Order Service and wants a preview environment running the new code without affecting production.

Design a request:

~~~yaml
request:
  kind: PreviewEnvironment
  team: commerce-orders
  repositoryRef: order-api
  pullRequest: 1842
  environment: preview
  profile: small
  dataSource: synthetic
  lifetimeHours: 48
  exposure: team-only
~~~

Expected output:

- Image built from the PR commit with a specific digest.
- Namespace/identifier containing the verified PR and team.
- ResourceQuota and CPU/memory limits.
- Dedicated ServiceAccount with least privilege.
- Config does not point to production DBs.
- Test database and message topics if needed.
- Preview URL accessible only to authorized team members.
- Logs/traces/dashboards labeled by preview operation, without secrets.
- Automatic cleanup when PR closes or TTL expires, with audit.
- Retries do not create duplicate environments.
- If provisioning fails midway, cleanup or a reconciler handles it.

Extended question: If a developer PR comes from an untrusted fork, should the workflow receive production secrets or broad cloud IAM roles? Separate trust levels, restrict secrets, sandbox the runtime, and control egress. Untrusted PRs do not automatically inherit the same privileges as reviewed code.

## 48. Takeaways

A successful platform team is not measured by the number of tools installed or how many operations they perform on behalf of developers. Success is shown when **development teams can complete common tasks quickly and safely, clearly understand ownership, find help, and operate services to reliable standards**.

Treat the platform as an **internal product** with customers, APIs, SLOs, a roadmap, documentation, support, and a lifecycle. Start with a few common golden paths; build end-to-end self-service with identity, policy, idempotency, observability, and audit; expand to day-2 operations based on evidence. The platform provides paved roads and guardrails, while service teams retain autonomy and accountability for their business systems.

The ultimate goal is to **reduce cognitive load, increase autonomy within governed boundaries, and improve change velocity without sacrificing reliability, security, or cost**.
