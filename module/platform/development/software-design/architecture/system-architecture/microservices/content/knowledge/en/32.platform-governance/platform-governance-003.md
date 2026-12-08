# Service Catalog, Ownership, and Operational Metadata in Microservices

## 1. Context: When a System Grows to Dozens or Hundreds of Services

Microservices let teams develop and release independently, yet the number of operational moving parts grows as well. An error in `checkout-service` might involve the API gateway, `inventory-service`, `pricing-service`, `payment-service`, a message broker, or a database managed by another team. During an incident, the urgent questions are usually not "which endpoints does this service expose?" but rather:

- Which team owns this service and who is currently on call?
- Which business capability does it serve, and how critical is it?
- Where are its repository, pipeline, artifacts, environments, and deployment regions?
- What are its exact SLOs, dashboards, logs, traces, and runbooks?
- Which services, topics, databases, and external providers does it depend on?
- Who approves changes, coordinates escalations, and decides on rollbacks?
- Is the service still active, or has it been replaced while lingering on old diagrams?
- How does a new team member find contacts and operational standards before changing code?

A **service catalog** is a structured collection of metadata that helps people and systems discover, understand, govern, and operate services and related entities. A catalog is not just a list of names: it links **business capability – technical component – owner team – documentation – observability – operational processes**.

A catalog delivers value when the question "who is accountable for this service, where is it running, and how do we recover it when it breaks?" can be answered from a trustworthy source kept close to real changes.

Lesson objectives:
1. Distinguish a service catalog from runtime service discovery and a traditional CMDB.
2. Define minimum metadata, ownership, and mandatory operational information.
3. Build an entity model, dependency relationships, and service lifecycle.
4. Design update sources from Git, CI/CD, cloud, Kubernetes, and telemetry.
5. Use the catalog in incident response, onboarding, platform engineering, and governance.
6. Define metadata quality checks, edit permissions, and anti-staleness mechanisms.
7. Practice creating a catalog entry and onboarding workflow for a new service in a Java microservices system.

## 2. How a Catalog Differs from Runtime Service Discovery

Both systems may store service names, yet they answer fundamentally different questions.

| Aspect | Service catalog | Runtime service discovery |
| --- | --- | --- |
| Question | What is the service, who owns it, how is it operated? | Which instance is currently healthy to receive a request? |
| Subjects | Logical service, team, API, dependency, system, domain | Pod, endpoint, address, healthy instance |
| Data lifecycle | Changes by day/commit/release and org updates | Fluctuates second by second |
| Sources | Git metadata, CI/CD, cloud inventory, owners, policy | Kubernetes Service/Endpoints, runtime registry, mesh |
| Users | Developers, SRE, security, architects, incident commanders | Load balancers, client SDKs, mesh, gateways |
| States | Active, proposed, deprecated, retired, ownership | Healthy, unready, terminating, unreachable |
| Contents | Runbooks, dashboards, SLOs, repositories, risk tiers | Network locations, health, routes/ports |
| Purpose | Governance, discovery, operations, risk management | Traffic routing and load balancing |

A service can have **one catalog entry** and **dozens of runtime instances** across multiple clusters. Scaling from 5 to 20 pods does not change ownership. Transferring service ownership from team A to team B does not necessarily change pod addresses.

A **CMDB (Configuration Management Database)** traditionally tracks configuration items and relationships across diverse assets—servers, networks, licenses, applications, and business services. A developer/platform service catalog can be a specialized layer or integrate with a CMDB; avoid creating two conflicting sources of truth for the same attributes.

An **API catalog** lists interfaces/APIs; it can be part of a service catalog. A service often exposes multiple APIs and may also have events, consumers, databases, and scheduled jobs. A catalog listing only OpenAPI specs without owners or runbooks falls short during incident response.

## 3. Entities Worth Modeling

A catalog design should not cram all relationships into free-text fields.

- **Domain:** major business area such as Commerce, Payments, Customer.
- **System:** group of components supporting a product capability, e.g., Checkout Platform.
- **Component/Service:** independently deployable application such as `order-service`.
- **API:** HTTP/gRPC interface provided or consumed by a component.
- **Event/Topic:** event contract and pub/sub channel.
- **Resource:** database, queue, bucket, cache, index, cluster, secret reference.
- **Team/Group:** organizational unit holding technical responsibility.
- **User/On-call Role:** scheduled responder or escalation group.
- **Environment/Deployment:** specific service instance in staging, production, region.
- **Documentation/Runbook:** design knowledge and operational procedures.
- **Dependency/Relationship:** consumes API, publishes event, owns data, depends on system.
- **SLO/Policy:** quality targets and governance requirements.

Conceptual relationship diagram:

~~~mermaid
flowchart TD
    D[Business domain: Commerce] --> S[System: Checkout]
    S --> O[Component: order-service]
    S --> C[Component: checkout-api]
    T[Team: Order Platform] -- owns --> O
    O -- provides --> A[API: Orders v1]
    O -- publishes --> E[Event: OrderCreated]
    O -- depends on --> I[Component: inventory-service]
    O -- owns --> DB[Resource: orders database]
    O -- operated by --> R[Runbook / SLO / on-call]
    O -- deployed as --> P[Production deployment]
~~~

Relationships have explicit direction and semantics. A team **owns** a component differently from how a component **consumes** an API; a service **depends on** a database differently from **owning** data. A dependency graph is useful only when direction and relationship types are consistently defined.

## 4. Minimum Metadata for a Service

An entry needs enough data for daily operational questions without becoming so heavy that teams skip it. You can start with this schema:

| Field | Example | Why it's needed |
| --- | --- | --- |
| serviceId | order-service | Stable, unique identifier |
| displayName | Order Service | Human-readable name |
| description | Create and manage order lifecycle | Explains business role |
| lifecycle | production | Indicates if component is actively in use |
| ownerTeam | team-order-platform | Clear accountability |
| technicalContact | Chat channel/group contact | Everyday change questions |
| onCall | Schedule or escalation policy | Incident assignment |
| backupOwner | Fallback team | Avoids single-person dependency |
| businessDomain | commerce | Discovery by capability |
| system | checkout | System-wide relationship view |
| repository | Source repo URL | Locate code and change history |
| pipeline | CI/CD URL | Locate builds/deploys, artifacts |
| documentation | Overview/API/ADR URL | Onboarding and design context |
| runbook | Operational guide URL | Actionable incident handling |
| dashboard | Operational metrics URL | Health and SLO visibility |
| alerting | Alert routing/policy | Identify signals and recipients |
| slo | Linked quality targets | Confirm user impact |
| criticality | Tier 1/2/3 per policy | Prioritize incidents and changes |
| dataClassification | Internal/Confidential/... | Determine data requirements |
| dependencies | APIs, topics, databases | Blast radius analysis |
| environments | prod/staging, region/cluster | Know where it runs |
| lastVerified | Metadata verification timestamp | Detect stale entries |

Not every field requires manual entry. Deployment clusters, image digests, and commits should be gathered from CI/CD or runtime inventory to reduce drift. Fields requiring accountability judgment, such as owner and business criticality, must be confirmed by an authorized team.

### 4.1. Identifiers and Naming Rules

Display names may change, but **serviceId** should remain stable across most renames. Basing IDs on display names can break dashboards, alerts, links, and dependency graphs on every rename. Establish:
- Rarely changing canonical IDs.
- Aliases or legacy names for transitions.
- Namespacing rules for colliding service IDs in large orgs.
- Explicit entity types and environments.
- Never use repo URLs as immutable primary keys because repositories can move.
- Block duplicate IDs and model a `retired` state instead of haphazardly reusing IDs.

When two services share a name across two business domains, provide disambiguation that does not rely on users memorizing current team names.

## 5. Ownership Is Accountability, Not Just a Name on a Page

Every production service needs at least one clearly designated **accountable owner** at the team level. Whoever wrote the most commits does not automatically become the owner. Repo authors, PR reviewers, on-call responders, product priority owners, and data owners can all be different people.

Define:
1. **Service owner team:** accountable for quality, architecture, lifecycle, SLOs, and technical decisions.
2. **Technical lead/contact:** focal point for design consultation, interface changes, and migrations.
3. **On-call responder:** person paged per schedule during an incident.
4. **Escalation owner:** person or group taking over if the primary responder cannot resolve it.
5. **Business owner:** confirms priorities and business impact when needed.
6. **Data owner/steward:** oversees data classification, retention, and relevant data governance rules.
7. **Platform dependency owner:** team owning shared infra like ingress, brokers, or database services.

An owner team stays stable while individual members come and go. **Never rely solely on an individual's name for long-term ownership** because people leave, transfer teams, or are off-shift. Link to a dedicated on-call schedule and fallback route.

### 5.1. Owner Does Not Mean On-Call Responder

The owner drives long-term improvements, roadmap decisions, and ultimate accountability; on-call responds at incident time. Separating these fields lets the catalog accurately answer:
- "Which team do I ask before changing `order-service`'s event schema?"
- "Checkout failed at 02:00—who gets paged?"
- "Who approves decommissioning a service?"

An owner team without an escalation path fails operational coverage. An active on-call schedule without an accountable owner hurts long-term maintenance.

### 5.2. Sample RACI for a Production Service

| Activity | Service owner | On-call | Platform/SRE | Security | Business owner |
| --- | --- | --- | --- | --- | --- |
| API & contract design | A/R | C | C | C | I |
| SLOs and capacity | A | R/C | R/C | I | C |
| Routine deployments | A/R | I | C | C | I |
| Incident triage | A | R | R/C | C if relevant | I |
| Backup/restore drill | A | R/C | R | C | I |
| Data classification | R/C | I | C | A/R depending on org | C |
| Decommissioning | A/R | I | C | C | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. This table is an example. Organizations must designate **one clear accountable role** per critical decision and adapt to real operating models rather than copying the table blindly.

## 6. Sample Git-Managed Markdown/YAML Entry

Illustrative custom YAML example, not a mandatory schema for any specific tool:

~~~yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  id: order-service
  name: Order Service
  description: Manage order creation and lifecycle state
  tags: [java, spring-boot, commerce]
spec:
  domain: commerce
  system: checkout
  lifecycle: production
  tier: tier-1
  ownerTeam: team-order-platform
  backupTeam: team-checkout-platform
  contacts:
    chat: https://chat.example/teams/order-platform
    onCall: https://oncall.example/schedules/orders
    escalation: https://oncall.example/policies/orders
  source:
    repository: https://git.example/commerce/order-service
    defaultBranch: main
    pipeline: https://ci.example/pipelines/order-service
  interfaces:
    - kind: http
      ref: orders-api-v1
    - kind: event
      ref: order-created-v2
  dependencies:
    - component: inventory-service
      type: synchronous
      criticality: required
    - resource: orders-db
      type: datastore
      criticality: required
  operations:
    runbook: https://docs.example/runbooks/order-service
    dashboard: https://metrics.example/d/order-service
    slo: https://slo.example/services/order-service
  security:
    dataClassification: confidential
    securityContact: team-appsec
  deployment:
    production:
      region: region-a
      cluster: commerce-prod
    staging:
      region: region-a
      cluster: commerce-staging
~~~

All URLs, team names, and systems in the example are fictional. Catalog contents **must never include secrets, tokens, private keys, passwords, personal data, or sensitive admin endpoints**. References to secret managers can be stored, never secret values.

An implementation might use Backstage Software Catalog, an internal developer portal, a custom service registry, or an integrated CMDB. Each platform has its own schema and ingestion flow; map this conceptual example to your real tool's format rather than copying it verbatim as an importable config.

## 7. Designing Sources of Truth by Metadata Type

A catalog is trustworthy when each field has a **canonical source, edit permissions, and sync rules**.

| Attribute | Recommended source | Controlling party |
| --- | --- | --- |
| Service ID, description, owner, lifecycle | Metadata in repo or control plane | Service owner |
| Teams and membership | Org directory/identity | Team administration/HR identity |
| Repository, pipeline | SCM and CI/CD platform | DevEx/platform |
| Build digest, commit | CI/CD provenance/release records | Automation |
| Current deployments | GitOps/Kubernetes/cloud inventory | CD/platform |
| API contracts | OpenAPI/AsyncAPI/protobuf/schema registry | API producer and consumers |
| Dashboards, alert routing | Observability/incident tools | Service owner/SRE |
| SLOs and error budgets | SLO registry or policy repository | Service owner + SRE |
| Data classification | Data governance/security inventory | Data owner/security |
| Cloud resources, databases | IaC, cloud inventory | Platform/resource owner |
| On-call schedule | Incident-management platform | On-call team |
| Incident history | Ticketing/incident platform | Incident commander/system |
| Deprecation status | Lifecycle workflow/architecture record | Service owner |

For instance, the catalog can **reference** a dashboard URL from repo metadata, while reachability is checked periodically. Never ask developers to manually update image digests after every deploy when the pipeline already knows them.

### 7.1. Per-Field Source of Truth, Not Necessarily One Database

A central store can aggregate from Git, CI/CD, and infrastructure without becoming the primary authority for every field. If an on-call schedule changes in the paging tool, the catalog must sync or link directly. Distinguish manually entered fields from auto-discovered ones so users do not edit values that connectors immediately overwrite.

### 7.2. Metadata Provenance

Stored metadata should record:
- Which source declared it.
- Who/which tool updated it.
- Update timestamp and revision.
- Which fields were verified by the service owner.
- Sync status and most recent errors.
- When re-verification is due.

That way, if the catalog says production has 6 replicas while Kubernetes reports 10, operators know whether it is stale data or a discrepancy to investigate, rather than trusting an unsourced number.

## 8. Service Catalog and Developer Portal

A useful developer portal built atop the catalog can:
- Search services by name, domain, tag, capability, owner.
- Open repositories, pipelines, API docs, and dependency graphs.
- View per-environment deployments and release revisions.
- Access dashboards, SLOs, alerts, on-call, and runbooks.
- Register new services via templates/Golden Paths.
- Display scorecards showing compliance with platform standards.
- Submit proposals to change owners or lifecycles.
- Track deprecations and migration guides.

The developer portal is the **discovery and action UI**, while the catalog is the **metadata and relationship graph**. They may live in one product, but data sources, edit permissions, and sync flows must be cleanly designed.

You do not need a complex portal when you only have 5 services. Start with consistent YAML/READMEs in Git and an auto-generated index page; evolve to a portal as discovery, governance, and self-service needs grow.

## 9. Layering Metadata: Static, Semi-Dynamic, and Dynamic

### 9.1. Relatively Static Metadata

Service ID, description, domain, data owner, criticality, or data classification typically change over weeks/months. Storing these in Git with PR reviews provides versioning and auditing.

### 9.2. Semi-Dynamic Metadata

Repository links, API versions, pipelines, on-call schedules, runbooks, lifecycles, and SLOs usually change with team reorgs, major releases, or operational updates. Keep references in Git and pull live status from the authoritative tools.

### 9.3. Dynamic Metadata

Current deployment digests, replica counts, health, incident state, firing alerts, or latest releases can change by the minute or second. This data should be **linked or auto-synced** from operational sources with visible timestamps and sync latency.

A catalog updated hourly should never claim to be a real-time source for pod health. Use runtime discovery for request routing; use the catalog to determine ownership and incident escalation paths.

## 10. Naming Conventions for Service IDs, Ownership, and Tags

Choose discoverable conventions:
- Lowercase, hyphenated, descriptive service IDs: `order-service`, `inventory-service`.
- Managed taxonomies with owners for domains and systems.
- Tags representing searchable technologies or traits: `java`, `spring-boot`, `kafka`, `postgresql`.
- Enum-defined criticality tiers so teams don't arbitrarily label everything "tier-0".
- Finite lifecycle states.
- Owners using **canonical team IDs**, never informal names like "Nam's team".
- On-call using maintained schedule/policy IDs or links.
- Stable URLs for SLOs and runbooks, avoiding personal documents.

Avoid unstandardized tags: `java17`, `Java-17`, `jdk17`, and `openjdk-17` split search results across four labels for the same thing. Use a controlled vocabulary and alias mappings to improve search.

### 10.1. Optional vs. Mandatory Fields

Not every service has an OpenAPI spec, a database, or its own SLO. Yet a production service needs at minimum:
- Valid owner team and escalation path.
- Traceable repository or deployment source.
- Business purpose.
- Active lifecycle and environments.
- Operational docs sufficient for incident handling.
- Criticality/risk tier per org policy.
- Data scope and critical dependencies, if any.

Non-applicable policy fields should be explicitly marked **not applicable with a reason**, rather than left ambiguously blank.

## 11. Service Lifecycle and State Transitions

A basic model:

~~~mermaid
flowchart LR
    A[Proposed] --> B[Experimental]
    B --> C[Production]
    C --> D[Deprecated]
    D --> E[Retired]
    B --> E
    C --> E
~~~

**Proposed:** in design, no production workload yet. **Experimental:** prototype/preview without production commitments. **Production:** actively serving real users or workloads. **Deprecated:** still running, but consumers should migrate off per replacement plan. **Retired:** no longer serving traffic; resources cleaned up or retained per retention policy.

Catalog lifecycle does not necessarily match semantic versioning. A production service can ship 30 releases without changing lifecycle. A deprecated service still needs an owner and on-call until fully removed.

### 11.1. Production Readiness Checklist

Before flipping status to `production`, verify per policy:
1. Owner team and backup contact.
2. Repository, build pipeline, artifact registry, and deployment mechanism.
3. SLO/SLI or approved exemption.
4. Dashboards, logs/traces, alert routes, and on-call.
5. Incident and rollback runbook.
6. API/event contracts and data ownership.
7. Data classification, secret/IAM setup, and dependency inventory.
8. Backup/restore or state-reconstruction strategy for durable data.
9. Capacity plan and change process.
10. Catalog entry populated and linked to actual deployments.

Do not turn checks into baseless bureaucracy. Requirements can differ appropriately between an internal batch worker and a payment gateway handling sensitive data.

### 11.2. Decommissioning Is Not Immediate Entry Deletion

When a service retires:
- Confirm all consumers have migrated off its APIs/topics.
- Stop traffic and background jobs.
- Revoke credentials, tokens, secrets, and IAM bindings.
- Handle databases, backups, and logs per retention policy.
- Clean up dashboards, alerts, DNS, gateway routes, and cloud resources.
- Record replacement service, retirement date, and final owner.
- Retain an archived catalog record for auditing and historical lookup.

Deleting entries before verifying dependencies/owners strips the org of incident and cost history.

## 12. Dependency Graphs Aid Incident Impact Analysis

A catalog holding only names and owners covers only the basics. A **dependency graph** reveals:
- Impact of modifying an API/event.
- Which systems must join DR drills.
- Escalation paths when a dependency fails.
- Consumers needing migration plans upon deprecation.
- Shared resources creating large blast radii.
- Why one team must coordinate upgrades with another.

For example, `order-service` calls `inventory-service` and `payment-service`, while publishing `OrderCreated` to `notification-service`. The catalog should distinguish:
- Synchronous dependencies (gRPC/HTTP).
- Asynchronous producer → topic → consumer.
- Databases or caches owned by a service.
- Shared platform dependencies (gateway, IAM, broker).
- Optional vs. required dependencies per business flow.

Declared dependencies are not automatically accurate. Cross-check them against distributed traces, service mesh traffic, API gateway routes, and topic consumer groups; however, telemetry has blind spots for low traffic, sampled traces, or out-of-band connections. Combine **owner declarations** with **observed evidence**.

### 12.1. Do Not Confuse the Deployment Graph with the Ownership Graph

Two services sharing a cluster does not mean they share an owner. One team may own three services running across three regions. Dependency graphs and ownership graphs must remain distinct relationships to support different queries.

## 13. APIs, Event Contracts, and Integration Docs

A service entry should link to communication contracts rather than pasting stale copies into description fields.

For HTTP:
- OpenAPI/spec link and version.
- Base endpoints per environment where needed, without credentials.
- Authentication schemes, retry/idempotency semantics, error models.
- Key consumers and deprecation policies.
- Rate/quota limits and API ownership.

For gRPC:
- Protobuf/schema repository and compatibility policy.
- Deadlines, auth, error mapping, and consumer dependencies.

For events:
- AsyncAPI/schema registry or event definitions.
- Producer owner, topic, consumers, event version.
- Retention, ordering scope, duplicate delivery/idempotency.
- Process for adding/modifying/removing fields.

Catalog entries can link to the authoritative spec source while storing API/event edges for querying. For example, when the `OrderCreated` schema changes, the service owner can identify which subscribers to notify.

## 14. Ownership of Data and Dependent Resources

Microservices aim for each service to own its business state. The catalog should express these edges, such as:
- `order-service` owns `orders-db`.
- `inventory-service` owns `inventory-db`.
- `notification-service` consumes `order-events`.
- `order-service` depends on `product-pricing` API.

Avoid listing "DB team owns `orders-db`" as a substitute for `order-service`'s business ownership. Platform DBAs may manage engine/backups, while the service owner remains accountable for schemas, query semantics, and domain data. Keep responsibility boundaries clear.

For shared databases or legacy monolith extractions, explicitly record the architectural debt: multiple services reading/writing shared schemas or tables, so separation plans or allowed contracts are tracked. Never hide coupling just to make the catalog look "textbook microservices".

### 14.1. Resources and Secrets

Resource metadata can point to database clusters, storage buckets, Kafka topics, Redis namespaces, or KMS key references. Never store passwords/secret values. Links to secret managers should also respect metadata access controls if secret names reveal internal topology.

Shared resources may be platform-owned, yet "service uses resource" edges are still needed for impact analysis during resource outages.

## 15. Minimum Operational Info for Production

Every production service should maintain a concise, current **operational overview**:

| Category | Contents |
| --- | --- |
| Purpose | Business flows, users, and critical outputs |
| Criticality | Criticality tier, impact if unavailable |
| SLI/SLO | Success ratio, latency, freshness, business completion |
| Deployment | Cluster, region, namespace, digest, config revision |
| Capacity | Normal/peak traffic, bottlenecks, autoscaling, quotas |
| Health | Readiness, liveness, dependency criticality |
| Observability | Dashboards, logs, traces, alerts |
| On-call | Schedule, escalation, backup team |
| Runbooks | Triage, rollback, cache reset, failover, recovery |
| Data | Database, backups, retention, classification |
| Dependencies | Downstream/upstream and degraded behavior |
| Security | Auth, IAM, secret owner, data residency |
| Change | Pipeline, release gates, change windows or policies |
| Incident history | Links to recent incidents and postmortem actions |

A page with 20 broken links is worse than short, accurate docs. The catalog should monitor link health and freshness.

### 15.1. Service Tiers and Operational Requirements

Tiers can reflect impact:
- Tier 1: outage affects core transactions, revenue, or severe obligations.
- Tier 2: significantly affects user experience or workflows, though degraded modes exist.
- Tier 3: batch, experimental, low-risk internal functions.

These are examples; organizations must formally define tiers and bind them to SLOs, on-call, backups, DR, review requirements, and security. Tiers must never be self-assigned based on "how important the team feels its service is".

## 16. Runbooks and Playbooks: Actionable Documentation

A **runbook** contains concrete steps to verify and mitigate known operational scenarios. A **playbook** covers higher-level coordination for broad events like region outages or data corruption.

A useful runbook includes:
1. Symptoms and associated alerts.
2. Impact scope and verification via metrics/business SLIs.
3. Links to dashboards, logs/traces, and verified queries.
4. Owner/on-call and escalation paths.
5. Safe steps to mitigate impact.
6. Required permissions, stop conditions, and confirmations before risky commands.
7. Rollback/roll-forward steps and data caveats.
8. How to verify successful recovery.
9. How to preserve evidence and link incidents.
10. Last updated timestamp and runbook owner.

### 16.1. Example: `order-service` 5xx Spike

~~~text
Alert: order-service success ratio dropped below SLO threshold
Triage:
  1. Check Order API dashboard by route/region/version.
  2. Compare image digests before/after release.
  3. Inspect DB connection pool, query latency, payment RPC.
  4. Check OrderCreated queue lag and retry timeouts.
  5. If errors affect only one region, check infrastructure incidents.
Mitigation:
  - Halt canary or toggle feature flag if linked to a release.
  - Consider rollback per schema compatibility policy.
  - Limit retries/throttle if a dependency is saturated.
Escalation:
  - On-call: order-platform
  - Database/platform: per policy if issue lies in shared infra
Success:
  - Business order creation and error budget burn return within thresholds.
~~~

This is a conceptual example, not executable production automation. Runbooks must never present destructive data-deletion commands for blind copy-pasting without preconditions, permissions, and confirmations.

## 17. SLOs, Alerts, and Response Accountability

The catalog should highlight business-relevant SLOs, not solely infrastructure metrics:
- API success rate and error budget.
- p95/p99 latency or ratio of requests below deadline.
- Message processing completion deadline.
- Data freshness or lag.
- Checkout/order completion ratio.
- Availability along critical dependency paths.

When an alert fires:
1. The alert carries the canonical service ID and catalog link.
2. The catalog points to the currently active on-call schedule.
3. The responder opens dashboards, runbooks, and deployment history.
4. The dependency graph helps identify affected upstream/downstream components.
5. The incident is tagged with the service ID and involved resources.
6. Post-incident, the owner updates runbooks/metadata if inaccuracies were found.

Thus, the service catalog is not just for navigation; it is an **incident context** layer shortening time-to-responder and system comprehension. However, a catalog outage must never block alerting: alert routing should remain independently operational in the on-call tool, with the catalog linking to it.

## 18. Integrating with CI/CD and GitOps

One way to curb staleness is declaring metadata alongside source code and dynamically syncing updates.

~~~mermaid
flowchart TD
    A[Service repository] --> B[Metadata validation CI]
    B --> C[Build / publish artifact]
    C --> D[Release & deployment records]
    A --> E[Catalog ingest]
    D --> E
    F[Team directory / on-call] --> E
    G[GitOps / cloud runtime] --> E
    H[API & event schema registry] --> E
    E --> I[Developer portal / search / scorecards]
    E --> J[Incident context / ownership graph]
~~~

In CI:
- Validate metadata files against schemas, required fields, and enums.
- Verify the owner team ID exists in the directory.
- Check repository/pipeline/runbook link reachability where feasible.
- Validate relationship targets exist or are declared.
- Confirm production services have on-call/escalation, dashboards, SLOs, or time-bound exemptions.
- Ensure deprecated services document migration/deprecation plans.
- Never force manual entry of runtime IPs, replicas, or digests when pipelines can detect them.

In CD/GitOps:
- Post-release, emit updates with `serviceId`, environment, cluster, commit, artifact digest, and deployment status.
- Prevent deployment records of one `serviceId` from overwriting another service.
- Maintain provenance with timestamps and update sources.
- Flag metadata drift or unknown running components rather than silently deleting entries.

### 18.1. The Catalog Must Not Be a Single Point of Failure for Pipelines

If the catalog backend is temporarily unavailable, define clear rules: which policies evaluate locally in CI (schema/owner files), which depend on centralized services, and whether trusted policy caches/snapshots keep operations running. Never let production deployments silently bypass policies just because the catalog didn't respond.

## 19. Contracts for Metadata-as-Code

Storing a YAML file in the repo allows:
- Reviewing metadata alongside code when creating services or changing ownership;
- Running schema validation and linting;
- Requiring owner-team approval when changing lifecycle/criticality;
- Auto-ingesting catalog entries from SCM;
- Preserving change history for auditing.

Illustrative policy engine logic:

~~~text
IF lifecycle == production THEN
    ownerTeam MUST exist
    onCall MUST exist or exemption MUST be approved
    runbook MUST exist
    dashboard MUST exist
    criticality MUST be classified
    sourceRepository MUST be traceable
END

IF lifecycle == deprecated THEN
    deprecationNotice MUST exist
    replacement OR retirementPlan MUST be documented
END

IF dataClassification == restricted THEN
    securityOwner MUST exist
    residencyPolicy MUST be defined
END
~~~

This is policy pseudocode. Organizations tailor rules by business risk and entity type. Exceptions must carry an owner, justification, expiration date, and audit trail, preventing permanent shortcuts.

## 20. Creating New Services via Golden Paths / Software Templates

A self-service platform flow can:
1. Developer selects a service type (Java API, Kafka worker, scheduled job).
2. Enters business domain, owner team, criticality, and target environments.
3. Template generates repository, build scripts, tests, Dockerfile, and CI/CD manifests.
4. Template inserts catalog metadata and sample documentation links.
5. CI validates metadata, secret policies, and license/dependency rules.
6. System provisions namespace/IAM/database per permissions.
7. Creates skeleton dashboards, alerts, runbooks, and on-call routes.
8. Registers the service in the catalog.
9. Before production, completes SLOs, dependencies, and operational readiness.

A **Golden Path** is a default route helping teams meet standards with minimal manual work, not a ban on all exceptions. Specialized services can use alternative templates if they satisfy equivalent policies.

### 20.1. Benefits and Limits

Strengths: cuts service setup time and missed ownership steps; standardizes resource naming, security baselines, and observability. Yet templates only guarantee **starting right**. Six months later, owners may change, runbooks may break, and dependencies may be added; hence continuous update mechanisms are vital.

## 21. Catalogs in a Java/Spring Boot Environment

Consider a Java service with a repository, Spring Boot Actuator, and OpenTelemetry metrics/traces. A catalog entry can link to:
- Repository with Java 21, Gradle/Maven, API specs.
- CI pipeline publishing container images.
- Helm/GitOps deployment definitions.
- Actuator health/readiness endpoints.
- Micrometer/Prometheus dashboards and trace backends.
- Runbooks, escalation, on-call.
- Database resources and Kafka event contracts.

Spring Boot provides operational endpoints depending on dependencies/configs and policies, but **does not automatically generate a full ownership catalog** from Actuator alone. Runtime health, build metadata, and ownership metadata can be linked together.

### 21.1. Illustrative Actuator Example

~~~yaml
spring:
  application:
    name: order-service

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  info:
    env:
      enabled: false
~~~

Illustrative config, dependent on Spring Boot version, Actuator, and an appropriate Prometheus registry. Never expose Actuator endpoints leaking system details to the public internet. The catalog holds **dashboard and runbook links**, while live health comes from protected metrics/probe systems.

### 21.2. Build Information

CI can attach to artifacts:
- `serviceId`/`order-service`;
- git commit SHA;
- build run ID;
- image digest;
- build timestamp;
- config revision.

This data should populate release records automatically and link to the catalog. Never expose raw environment variables or secrets on `info` endpoints just to feed a developer portal.

### 21.3. Kubernetes Labels and Annotations

A deployment manifest can carry standardized labels:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: commerce-prod
  labels:
    app.kubernetes.io/name: order-service
    app.kubernetes.io/part-of: checkout
    app.kubernetes.io/managed-by: gitops
    platform.example/service-id: order-service
    platform.example/owner-team: team-order-platform
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: order-service
  template:
    metadata:
      labels:
        app.kubernetes.io/name: order-service
        platform.example/service-id: order-service
    spec:
      containers:
        - name: order
          image: registry.example/order-service@sha256:<approved-digest>
          ports:
            - containerPort: 8080
~~~

This is a minimal example, incomplete for production: it lacks resource constraints, probes, security contexts, service accounts, and policies. Custom namespace labels follow hypothetical conventions. A collector can use service IDs to match running deployments against the catalog, but must never trust unvalidated workload labels to spoof ownership or bypass security.

## 22. OpenTelemetry and Observability Identifiers

In tracing/metrics systems, maintain stable identifiers like `service.name` and `deployment.environment`. If catalog metadata says `order-service` while telemetry reports `orders-api`, search and dependency graphs lose correlation. Manage mappings and aliases in the catalog.

Example trace attribute set:
- `service.name`: `order-service`
- `service.version`: `1.8.3`
- `deployment.environment.name`: `production` (exact key depends on semantic convention/version)
- `k8s.namespace.name`: `commerce-prod`
- `k8s.cluster.name`: `commerce-main`
- `cloud.region`: `region-a`

Avoid placing responder emails, tokens, `userId`, `orderId`, or customer data into high-cardinality **metric labels**. Link `serviceId` and environment to runbooks/catalogs via dashboard URLs rather than copying personal details into every time series.

The catalog can derive dependency graphs from traces, though trace sampling does not guarantee observing rare calls. Owner/spec-confirmed relationships must still be preserved.

## 23. Security and Catalog Access Control

A catalog contains extensive internal data: repositories, topology, dependencies, contacts, network locations, data classifications, incidents, and operational docs. Do not make all of it public by default.

### 23.1. Read Permissions

- Internal developers can look up owners, API contracts, and runbooks per role.
- SRE/incident responders get broader access to operational links.
- Security can view data classifications, dependencies, and policy evidence.
- Customers or partners see only intentionally published metadata.
- Private network/architecture info or sensitive runbooks may require elevated access.

Do not store secrets in the catalog. Any metadata useful for attacking infrastructure must be classified and access-restricted accordingly.

### 23.2. Edit Permissions

Metadata-as-code typically enforces:
- Service owners edit their service metadata via PRs.
- Platform manages schemas, taxonomies, and policies.
- Security/data governance verifies sensitive classification fields.
- Directory/on-call systems serve as automated sources for membership/schedules.
- Automation writes only assigned fields, never overwriting PR-reviewed owners.

Audit changes to owners, SLOs, criticality, escalation routes, and lifecycles, as they affect incident handling and legal accountability.

### 23.3. Preventing Ownership Spoofing

If someone can edit YAML to delete an owner or transfer ownership to an unaware team, the catalog loses integrity. Require approval from the outgoing/incoming owners or platform owner for transfers, verifying the target team exists and accepts accountability. Never treat an arbitrary user-typed owner string as proof of team consent.

## 24. Search, Taxonomy, and User Experience

A service should be searchable by:
- Name, aliases, and description.
- Business capability or domain.
- Owner team and incident responder.
- Provided or consumed APIs.
- Technology stack.
- Tier/criticality and lifecycle.
- Owned data or resources.
- Deployed cluster/region.

To keep the catalog usable:
- Define controlled vocabularies for domains, systems, and tags.
- Feature owner, runbook, and dashboard prominently on the main service page.
- Distinguish active, deprecated, and retired services in search results.
- Support deep links to dependency graphs and deployment history.
- Show timestamps/provenance for dynamic info.
- Clearly flag missing sources or stale entries.
- Avoid sleek UIs where every link leads to an inaccessible page.

For example, a developer searching "payment" might see `payment-service`, `payment-api`, `PaymentAuthorized` event, and the `Payments` team. Results should show relationships rather than returning four flat items without context.

## 25. Scorecards: Measuring Operational Readiness

A **service scorecard** surfaces compliance evidence against platform standards, such as whether a production service has:
- A verified owner team.
- Working runbooks and on-call routes.
- SLIs/SLOs and dashboards.
- CI/CD with artifact traceability.
- Declared dependencies and data classification.
- Security scans and secret/IAM baselines.
- Backup/DR drills per tier.
- Any overdue incident follow-ups.

A scorecard is useful when it highlights **actionable gaps and owners**, rather than acting as an abstract badge.

### 25.1. Avoiding Misaligned Gamification

If high scores only require filling out fields, teams may enter placeholder runbooks, meaningless SLOs, or fake owners to pass gates. Scorecards should combine:
- Completeness: fields exist.
- Validity: links resolve, enums and entities are valid.
- Freshness: recently confirmed or synced within window.
- Coverage: key relationships are complete.
- Operability: runbooks/alerts/DR drills have been tested.
- Ownership confidence: owners actively acknowledge accountability.

Never equate high metadata scores with "high service quality". The catalog measures discoverability/governance/operability; runtime quality requires SLOs, incident data, and testing.

## 26. Data Quality and Drift Detection

Catalogs lose value when services evolve while entries stagnate:
- Repos are renamed.
- Teams dissolve or transfer responsibilities.
- Pipelines move to new systems.
- Runbooks are deleted.
- Decommissioned services remain marked `production`.
- Unregistered services run in production.
- New APIs ship without consumer edges in the dependency graph.
- On-call schedules lose active responders.

Implement multi-layered checks:

| Check | Suggested frequency | Detection method |
| --- | --- | --- |
| Valid YAML/schema | Every PR | Schema validation in CI |
| Service ID/owner exists | Every PR and periodically | Cross-check against team directory |
| Repo/pipeline/runbook links | Periodically | Link checker and authenticated API connectors |
| Unregistered running services | Daily or per deploy | Compare Kubernetes/cloud inventory |
| Overdue owner/on-call verification | Appropriate cadence | Owner attestation, schedule links |
| API/event dependency changes | On contract release | Spec registry + telemetry |
| Production lifecycle with no deploys | Periodically | Compare CD records and runtime |
| Digest/config source mismatch | Post-deploy | Release records and runtime discovery |

### 26.1. Do Not Auto-Delete Entries Solely for Lack of Traffic

A weekly scheduled job or standby DR service may emit no traffic for days. If a detector equates "no traces" with "dead service", it will falsely delete catalog entries. Consider workload type, lifecycle, deployment inventory, and owner confirmation.

### 26.2. Metadata Confidence

You can display status indicators:
- **Verified:** sourced and confirmed within expected window.
- **Stale:** unsynced or unverified for too long.
- **Conflict:** two sources report conflicting values.
- **Unknown:** insufficient evidence.
- **Not applicable:** field does not apply, with reason.

This is a suggested model; status should attach to **individual fields or field groups** as needed. An entry with a verified owner but stale deployment state shouldn't carry a single blanket "all accurate" badge.

## 27. Ownership Transfers During Reorganizations

Moving a service from team A to team B takes more than editing one string:
1. Identify outgoing owner and receiving team/department.
2. Inventory responsibilities: roadmap, SLOs, on-call, incidents, backlog, data, security.
3. Hand over runbooks, architecture decisions, known risks, and release processes.
4. Update access across SCM, CI/CD, cloud, secrets, dashboards, and alerts.
5. Team B takes over with active on-call and escalation schedules.
6. Update catalog owner, contacts, and related links.
7. Record effective date and audit log.
8. Verify post-handover that test alerts reach recipients and pipelines can deploy and roll back.

Never change the catalog owner while leaving alert routes pointing at a disbanded team. Metadata must reflect **a completed organizational process**, not just a merged PR.

## 28. Incident Response from the Service Catalog Page

When checkout error rates spike, an incident commander can follow:

~~~text
Alert: checkout success ratio < SLO
  ↓
Service ID: checkout-api
  ↓
Catalog: owner team, on-call, tier, runbook
  ↓
Dashboard and release timeline
  ↓
Dependency graph: order-service, payment-service, inventory-service
  ↓
Look up owners of failing dependencies
  ↓
Coordinate triage, mitigation, recovery
  ↓
Tag incident with affected services
  ↓
Postmortem and update metadata/runbooks
~~~

A practical service page can feature an "Incident quick access" section holding at least: on-call, status dashboard, runbook, recent deployments, dependencies, and incident channel per policy. If links fail, offer fallback contacts from the team directory.

### 28.1. Questions to Answer in the First 2 Minutes

- Who is currently on call for this service?
- Is a new release rolling out?
- Which SLOs and critical traffic flows are impacted?
- Which dependencies are failing, or is there a shared platform incident?
- What safe mitigations does the runbook authorize?
- Is there durable data requiring protection before rolling back?

The catalog does not resolve incidents directly; it cuts the cost of **locating people, docs, and context**.

## 29. Integrating Alerting and Paging Systems

Service owners and on-call schedules should link to an independently accessible incident management system. Alert routing can use:
- Service ID.
- Environment/region.
- Severity.
- Business capability.
- Dependency or resource type.
- Escalation policy.

Example alert labels:
~~~yaml
labels:
  service_id: order-service
  environment: production
  severity: page
  team: team-order-platform
annotations:
  runbook_url: https://docs.example/runbooks/order-service
  catalog_url: https://portal.example/catalog/order-service
~~~

This YAML illustrates the concept, not a complete alerting config. Never route pages using unvalidated team labels that could send critical alerts to the wrong recipients. During ownership transfers, update alert routing policies and test delivery.

## 30. Deployment-Level and Environment-Level Metadata

A logical service typically has one owner yet deploys to multiple targets:
- test, staging, production;
- region A and region B;
- tenant-dedicated or shared deployments;
- canary/baseline;
- blue/green environments.

Per-deployment metadata includes:
- `serviceId` and environment.
- cluster/namespace/region.
- image digest, revision, config version.
- deploy timestamp, release owner, rollout status.
- controlled endpoint references.
- workload identity and resource references.
- live health reference.

Never collapse all deployments into a single "healthy" indicator. Staging might fail while production is fine; region A might be healthy while region B is degraded. Catalog users must see **which scope's status they are viewing**.

### 30.1. Source Code Does Not Equal Deployment

One repository may hold multiple deployable services (monorepo). Conversely, one logical service may span multiple repositories (app, infra, API specs). The catalog should cleanly support many-to-many models rather than assuming "1 repository = 1 service".

A queue consumer and an HTTP server may share a codebase yet scale, deploy, and page independently; if operated independently, represent them as two components in the same system.

## 31. Automated Service Discovery and Its Limits

Systems can discover services from:
- GitHub/GitLab repository topics and metadata files.
- Kubernetes Deployments/Services/Ingress.
- CI/CD pipeline definitions.
- OpenAPI/AsyncAPI spec registries.
- Cloud tags and infrastructure-as-code.
- Service meshes/traces.
- Package/artifact registries.

However, **technical discovery** cannot always infer business domain or accountability. A Deployment named `test-order-v2` is not necessarily a separate production service; a database may be platform-owned for infra yet order-owned for data.

Typical workflow:
1. Discover candidate component.
2. Match against registered service IDs.
3. If unmatched, prompt for owner confirmation instead of guessing.
4. Enrich metadata from authoritative sources.
5. Detect conflicts and queue for resolution.
6. Publish qualified entries.
7. Retain provenance on automated fields.

Never use self-declared runtime labels to grant access to sensitive resources; the catalog is an informational layer, not a default IAM authority.

## 32. Just-Enough Governance Without Hurting Team Autonomy

In microservices, a platform team can set shared standards:
- Mandatory service IDs and owners.
- Data classification and criticality taxonomies.
- Golden Paths for service creation.
- Production SLOs/runbooks/on-call.
- Dependency contracts and deprecation plans.
- Metadata schema/linting and release traceability.
- Review/exception policies when needed.

Yet service teams still own architecture and release cadences within guardrails. The catalog must not become a manual approval gate for minor changes. Automatable policies belong in CI and metadata schemas.

### 32.1. Two-Way Responsibility

**Platform team:** defines schemas, maintains tooling, standardizes integrations, developer portal, policy engines, scorecards, and drift detection.

**Service team:** owns accuracy of business/ownership metadata, operational docs, links, SLOs, and critical dependencies.

**SRE:** helps define readiness, standard alerts/runbooks, RTO/RPO assessments, and incident recovery.

**Security/data governance:** supports data classification, security ownership, compliance, and audits.

Never dump the entire burden of updating the catalog onto one platform team; they cannot track every business change across hundreds of services.

## 33. Common Anti-Patterns

### 33.1. A Catalog That Is Just a Spreadsheet of Service Names

Without owner teams, runbooks, and operational links, responders still ask around across departments during incidents. Starting minimal is fine, but prioritize operational data.

### 33.2. Single Individual Listed as Owner

When that person changes teams or leaves, the service becomes orphaned. Use canonical team IDs and on-call schedules with backups.

### 33.3. One Team Manually Enters All Catalog Data

The platform team won't know every time a service changes APIs, owners, or datasets. Use metadata-as-code and connectors with clear ownership.

### 33.4. Treating Automated Discovery as Complete

Runtime inventories know which pods run, not business ownership, data stewardship, or decommission conditions. Combine owner declarations with runtime evidence.

### 33.5. Declaring Every Dependency as Untyped "dependsOn"

A data ownership link differs from synchronous RPC or an optional feature. Impact analysis and incidents require type, direction, and criticality.

### 33.6. Using the Catalog for Real-Time Service Discovery

Catalogs carry sync lag; never let load balancers route endpoints from the catalog instead of runtime discovery designed for health and traffic.

### 33.7. Pretty Portal with Broken Links

Lacks link checks, owner checks, or freshness tracking. Practice: link validation, owner verification, staleness signals, and pragmatic scorecards.

### 33.8. Every Field Mandatory from Day One

Too many fields push developers to enter placeholders or low-quality entries. Choose a minimum viable catalog, expand by lifecycle/tier, and automate sourced fields.

### 33.9. Exposing Sensitive Data in the Catalog

Docs containing secrets, private network diagrams, or personal info shared too widely. Apply classification, access controls, and references rather than storing secrets.

### 33.10. Immediately Deleting Retired Services

Loses dependency and incident history. Keep archived records with proper lifecycle and retention policies.

## 34. Metrics for Evaluating Catalog Effectiveness

Do not judge solely by entry count. Useful KPIs/metrics include:

| Metric | Interpretation |
| --- | --- |
| Coverage | % of production workloads linked to the service catalog |
| Ownership coverage | % of production services with a valid owner team |
| Operational readiness | % of production services with on-call, runbook, dashboard |
| Link validity | % of critical links passing authorized reachability checks |
| Freshness | % of key fields updated/verified within threshold |
| Unowned services | Count of services lacking a contactable owner |
| Unknown workloads | Count of running workloads unmatched in the catalog |
| Dependency coverage | % of services declaring critical dependencies |
| Onboarding time | Time to find the right service/owner or register a new one |
| Incident lookup time | Time from alert to locating owner/runbook |
| Ownership transfer lead time | Time for full handover during team transfers |
| Retirement hygiene | % of retired services with access/resources properly revoked |

Ratios need clear denominators. Computing against all repositories instead of **production deployable components** skews results. Never use metrics alone to judge individuals; read context and drive improvement plans.

### 34.1. Example Improvement Over Two Cycles

Suppose an org has 120 production services. Initially, 80 have valid owners, 50 have runbooks, and 30 have SLO links. After introducing Golden Paths, CI metadata linting, and a cleanup drive:
- 120/120 have owners.
- 110/120 have valid runbooks.
- 90/120 have SLOs or approved exemptions.
- 5 unknown workloads discovered and added.

Numbers are illustrative. What matters is reducing incidents with missing responders, broken links, and recovery times—not just field completion percentages.

## 35. Phased Implementation Plan for a Service Catalog

**Phase 1 — Trustworthy inventory:** populate `serviceId`, name, description, domain, `ownerTeam`, repository, and lifecycle. Reconcile against production workloads to spot missing services.

**Phase 2 — Operability:** attach on-call/escalation, dashboards, runbooks, SLOs, and criticality. Prioritize high-business-impact and incident-prone services.

**Phase 3 — Relationships:** add API/event/resource ownership, dependency graphs, and data classifications. Cross-check with contract repos and traces.

**Phase 4 — Automation:** metadata-as-code, CI schema validation, SCM/CI/CD/Kubernetes connectors, drift detection, and owner attestation.

**Phase 5 — Self-service/governance:** Golden Paths, software templates, scorecards, onboarding/retirement workflows, access controls, and tier-based policies.

**Phase 6 — Measure improvement:** track coverage, freshness, owner lookup, and incident lookup times; resolve conflicting sources.

Rollout should match organizational capacity. For a small team, YAML files plus an index README suffice. Across hundreds of services and many teams, a developer portal and automated data-ownership pipelines pay off.

## 36. Practice Exercise: Building a Catalog for an E-Commerce Platform

A system has these microservices:
- `product-service`: manages products.
- `inventory-service`: reserves and releases stock.
- `order-service`: creates and updates orders.
- `payment-service`: calls payment partners.
- `notification-worker`: sends async notifications.

Each service has its own repo and CI, uses PostgreSQL or Redis, and communicates over HTTP and Kafka. Current state:
- Three new repositories have no known owner.
- `order-service` runs in production with alerts, yet no runbook.
- Two teams both claim ownership of `payment-service`.
- `notification-worker` lacks an HTTP endpoint, so it was omitted from the catalog.
- A Kafka topic was renamed, yet the dependency graph still lists the old name.
- Product team linked a personal dashboard that was later deleted.
- During a region outage, nobody knows which service to recover first.

**Task A — Entity design:** define domain, system, component, API, topic, database/resource, and relationships for the five services.

**Task B — Ownership:** assign accountable team, on-call, fallback, and data owner; for `payment-service`, outline an ownership conflict resolution workflow.

**Task C — Metadata entry:** write a complete catalog YAML for `order-service` including owner, repo, pipeline, on-call, dashboard, runbook, SLO, criticality, and dependencies.

**Task D — Validation:** write at least 7 CI rules checking metadata before production deploys. Distinguish manual fields from runtime-collected ones.

**Task E — Incident flow:** when checkout errors spike, use the catalog to trace dependencies and owners, proposing a triage flow linked to SLOs/metrics/rollouts.

**Task F — Drift:** design detection for renamed topics, broken dashboard links, non-existent owner teams, and unknown production workloads.

**Task G — Lifecycle:** describe step by step promoting `notification-worker` from experimental to production, and retiring an old API/event.

**Task H — Security:** specify fields safe for internal visibility, fields needing restricted access, and data that must never enter the catalog.

The result should demonstrate that any authorized responder can answer: "what is this service, who owns it, where does it run, what does it depend on, and how do we handle failures?" without relying on one person's memory.

## 37. Self-Check Questions

1. How do a service catalog and runtime service discovery differ in data lifecycle?
2. Why is a repository URL not always a good service ID?
3. What three distinct needs do owner team, technical contact, and on-call schedule solve?
4. Can a microservice have two APIs and one event, and how should the catalog model that?
5. How do you select the source of truth for each metadata type?
6. Why shouldn't image digests or replica counts be entered manually after each release?
7. What failure occurs if the on-call schedule changes while the catalog keeps an old link?
8. How can you prevent a catalog from going stale during team reorganizations?
9. Can true ownership be discovered solely from service mesh traffic?
10. Why must dependency direction and type be represented?
11. What is the difference between `deprecated` and `retired` lifecycle states?
12. Why does a background worker with no API still need a catalog entry?
13. How do you prevent source code and runtime from declaring conflicting owners?
14. Does a scorecard with 100% required fields prove a service is stable?
15. What information must not be placed in a public-facing catalog?
16. How do service tiers affect SLO, DR, on-call, and release gate rules?
17. What steps must a catalog support during ownership transfers?
18. Why must runbook links remain accessible during a primary system outage?
19. How do you detect running production services missing catalog entries?
20. Why keep archived records when retiring a service?
21. How do you model tenant-dedicated deployments under one logical service?
22. How should an unavailable catalog system affect CI/CD?
23. Why should a catalog link SLOs rather than just green/red health?
24. What mechanism ensures an assigned owner has actually accepted accountability?

## 38. Summary

**A service catalog is the map of accountability and operational knowledge in a microservices system.** It connects technical entities with business capabilities, owner teams, APIs/events, resources, deployments, SLOs, dashboards, runbooks, and incident procedures.

A good catalog does not need to force all data into a single database; it needs **canonical sources, update mechanisms, provenance, and access controls defined per field**. Static data can live in Git via PRs, while deployment state and on-call schedules should be linked or synced from operational tools.

Ownership is actionable accountability: services have accountable teams, active responders, escalation paths, and handover workflows during org changes. The catalog must support active, deprecated, and retired services while managing dependency graphs for change and incident impact analysis.

In large-scale microservices architectures, **service catalog + metadata-as-code + developer portal/Golden Paths + drift detection** let teams release independently without losing discoverability, accountability, security standards, or recovery capabilities across the system.
