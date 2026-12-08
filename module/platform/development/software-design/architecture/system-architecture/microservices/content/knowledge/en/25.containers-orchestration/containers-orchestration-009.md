# Evaluating When a Simpler Platform Than Kubernetes Is Enough

## 1. Lesson Objectives

In a microservices architecture, having multiple independent services does not automatically require deploying on Kubernetes. Kubernetes solves multi-node container orchestration, replica recreation, internal routing, resource scheduling, versioned rollouts, and policy enforcement. Yet Kubernetes is also a distributed system that must be configured, secured, monitored, upgraded, and operated. When actual requirements are modest, **a simpler platform can deliver equivalent reliability within target bounds at lower total cost**.

This lesson walks through deciding among virtual machines (VMs) with `systemd`, Docker Compose, PaaS, managed container/serverless platforms, and Kubernetes. The goal is choosing **the simplest platform that meets proven requirements**, rather than picking tools out of popularity or speculative "future-proofing."

You will learn how to:

1. Separate application architecture decisions from deployment platform decisions.
2. Quantify SLOs, RTO, RPO, traffic, operational capacity, and compliance constraints.
3. Compare responsibility boundaries across VMs, Compose, PaaS, managed containers, and Kubernetes.
4. Build hard-constraint gates, weighted scoring matrices, and Total Cost of Ownership (TCO) models.
5. Design a "simple yet production-ready" setup with versioned deploys, rollbacks, secrets, observability, and backups.
6. Recognize concrete growth triggers that justify adopting Kubernetes.
7. Write an ADR and an evidence-based platform evolution roadmap.

Examples center on an ordering system with Order, Payment, Inventory, Notification, an API Gateway, a database, and a message broker. Figures, configs, and provider capabilities in examples are illustrative and must be calibrated to your real system.

## 2. Containers, Microservices, and Orchestration Are Three Separate Decisions

**Containers** package an application and its runtime environment. **Microservices** organize a system around business capabilities, service contracts, and independent deployment lifecycles. **Orchestration** manages placement, replica counts, restarts, networking, rolling updates, resources, and recovery.

Valid combinations include:

- Running a monolith inside a container.
- Running multiple microservices across VMs with `systemd`.
- Running a few containers on one host with Docker Compose.
- Deploying independent services on a PaaS without managing nodes.
- Running APIs and workers on a managed container service with autoscaling.
- Running Kubernetes to orchestrate diverse workloads under unified policies.
- Combining approaches where responsibility boundaries are clear.

Separating needs from tools:

| Need | Solvable on a Simpler Platform? | Notes |
|---|---|---|
| Packaging a Java service | Yes, container or JAR | Does not require Kubernetes |
| Restarting on process crash | Yes, `systemd`, container runtime, or PaaS | Does not provide HA if the host dies |
| HTTPS and custom domains | Yes, reverse proxy, LB, or PaaS | Must manage TLS and certificate renewal |
| Running 2–3 API replicas | Yes, multiple VMs or managed replicas | Needs load balancing and data consistency |
| Versioned image deployments | Yes, CI pipeline + registry | Pin digests and maintain release records |
| Centralized logging | Yes, log agents or provider logs | Needs retention, alerts, and access controls |
| Traffic autoscaling | Supported by many managed platforms | Verify quotas, cold starts, and backpressure |
| Multi-zone failover | Available on managed platforms | Verify real failure-domain isolation |
| Complex custom scheduling/policies across workloads | Harder on simpler platforms | Kubernetes may fit well |
| Operators, CRDs, and internal self-service platforms | Requires extensible control plane | Strong case for Kubernetes |

**Service count alone is not a valid metric.** Eight stateless APIs with steady traffic and a managed database run comfortably on a PaaS. Three workloads requiring GPU scheduling, intricate network segmentation, and distributed jobs may justify an advanced orchestrator.

## 3. What Does Kubernetes Actually Solve?

Common Kubernetes primitives:

- §Deployment§ manages replicas and rolling updates.
- §Service§, §EndpointSlice§, and Ingress/Gateway components handle discovery and routing.
- §ConfigMap§, §Secret§, and workload identity integrations distribute configs and credentials.
- §Job§ and §CronJob§ execute finite and scheduled tasks.
- §HorizontalPodAutoscaler§ scales replicas against supported metrics.
- §PersistentVolume§ links stateful workloads to lifecycle-managed storage.
- RBAC, admission policies, quotas, scheduling rules, and controllers enforce governance.
- Extensibility via custom resources and operators when genuinely needed.

Kubernetes **does not automatically solve**:

- Double charges, overselling, or retries lacking idempotency.
- Schema migrations and backward compatibility across services.
- Database design, backup/restore, and data integrity.
- Application deadlocks, slow queries, timeout chains, or retry storms.
- SLAs, on-call rotations, incident response, or operational ownership.
- End-to-end business metrics and cross-service workflow correctness.
- Misconfigured secrets, weak IAM, or missing audit logs.
- Outage survival if every replica depends on one failed database.

A service with broken business logic stays broken on Kubernetes; extra replicas can even worsen race conditions. Before switching platforms, verify whether **the bottleneck is orchestration or application/data design**.

## 4. Five Practical Platform Tiers

### 4.1. VMs with `systemd` or a Container Runtime

Fits a single or handful of services with predictable traffic, Linux-savvy engineers, and no complex autoscaling. A VM can run Java JARs directly or host containers; `systemd` or the container runtime handles restarts and basic logging.

Strengths: minimal moving parts, easy debugging, predictable bills. Weaknesses: the team owns OS patching, hardening, secret delivery, backups, provisioning, and failover. **A single VM is a single point of failure** without redundancy, even when processes auto-restart after crashes.

### 4.2. Single-Host Docker Compose

Compose declares services, volumes, networks, environments, restart policies, and startup dependencies. Ideal for local/test setups and small systems that accept single-host limits.

Compose ensures repeatable configuration, yet lacks multi-node scheduling, cluster failover, or multi-node autoscaling. §depends_on§ coordinates startup sequencing only; **it never guarantees a dependency stays healthy at runtime**. You still must engineer volume backups, secrets, rolling updates, monitoring, and host recovery.

### 4.3. Application PaaS

A Platform as a Service accepts source or container images and manages runtime execution, deployments, SSL/TLS, routing, logs, and scaling. Great for product-focused teams lacking platform engineers whose workloads fit provider constraints.

Inspect limits carefully: private networking, supported runtimes, background jobs, request timeouts, regions, instance affinity, startup limits, secrets, quotas, and pricing curves. Never assume every PaaS offers identical HA or security isolation.

### 4.4. Managed Container / Serverless Container Platforms

Teams supply container images plus resource/concurrency limits while the platform manages underlying infrastructure. Well suited for stateless HTTP APIs and bursty workers, though you must evaluate cold starts, max job durations, persistent connections, egress costs, and data locality. Under steady high load, pricing may diverge sharply from VMs or clusters.

### 4.5. Self-Managed or Managed Kubernetes

Fits multi-team environments, complex policies, custom scheduling, multi-zone topologies, private networking, custom operators, and extensible control planes. Managed Kubernetes offloads portions of control-plane upkeep, yet workload security, add-ons, networking, cost control, upgrades, and day-2 operations still demand dedicated owners.

Teams without cluster operators must budget for learning curves, runbooks, incidents, upgrades, and security. Conversely, once a shared Kubernetes platform matures, the marginal cost of onboarding another service drops substantially.

## 5. Analyze from Requirements, Not Technology Names

Start evaluations with a structured requirements table:

| Category | Questions to Answer | Evidence |
|---|---|---|
| Business | What do users need and when? | SLAs/SLOs, critical workflows |
| Traffic | Average/peak RPS, concurrency, growth rate? | Metrics, forecasts |
| Reliability | Can a host or zone failure cause downtime? | RTO/RPO, error budgets |
| Deployment | Release cadence, canary/rollback needs? | Release history |
| Workloads | APIs, streams, queue workers, batch, GPUs? | Architecture diagrams, process profiles |
| Data | Where does state live; how is it backed up? | DB/storage inventory |
| Networking | Internal routes, private links, TLS? | Threat model |
| Security | IAM, secret rotation, audits, tenant isolation? | Policies, test results |
| Compliance | Data residency, retention, encryption? | Formal mandates |
| Team | Who handles incidents and upgrades? | On-call roster, skills |
| Finance | Infra bills, engineering labor, incidents, tooling? | TCO model |
| Future | What measurable threshold triggers a change? | Growth triggers |

Replace vague labels like "enterprise grade" or "scalable" with measurable criteria: "sustain 250 req/s with P99 under 1 second," "losing one instance loses under 1% of in-flight transactions," or "restore the database within 30 minutes with at most 5 minutes of data loss."

## 6. Hard Constraints vs. Weighted Preferences

**Hard constraints** are non-negotiable gates. Any option failing one is disqualified unless paired with a verified mitigation:

- Data residency/region boundaries.
- Mandatory protocol support, connection lifetimes, or specialized hardware.
- Quantified RTO/RPO and failover requirements.
- Mandatory private networking, identity federation, secrets, and audit trails.
- Sufficient peak quotas and timely quota-increase SLAs.
- Encryption, backup, data-access, and compliance mandates.

**Preferences** are desirable tradeoffs scored with weights:

- Low onboarding friction for engineers.
- Lower overall cost.
- Faster deploy turnaround.
- Portability.
- Easy integration with existing CI/CD.
- Ease of observability, debugging, and incident response.
- Flexibility for future evolution.

Never let high "developer ergonomics" scores mask a failed hard constraint. Conversely, never build a complex cluster today for hypothetical capabilities years away without a business case.

## 7. When a Simpler Platform Is Sufficient

Common signs that simpler wins:

1. Current and peak traffic have passed load tests within platform limits.
2. P95/P99 latency, error rates, and workflow completion meet SLOs.
3. HA/recovery meets RTO/RPO under the chosen architecture.
4. Apps implement proper health checks, graceful shutdown, and logging/metrics/alerts.
5. Pipelines pin artifact/image versions, run smoke tests, and support fast rollbacks.
6. Databases/queues have tested backups, restores, and replication where needed.
7. Secrets and permissions are centrally managed with zero hardcoding.
8. Security and compliance are verified in realistic environments.
9. Runbooks exist and the current team can handle on-call incidents sustainably.
10. Total operational and incident cost stays below or on par with complex alternatives.

A 5-service system in one region using a managed DB and queue, peaking at 200 RPS, deploying a few times weekly with four engineers often thrives on managed containers. Still, "sufficient" is a hypothesis—prove it with load tests, failure tests, and TCO math.

### 7.1. "Sufficient" Never Means "Zero Operational Engineering"

Even without Kubernetes, you still own TLS, network isolation, identity, secrets, backups, observability, deployments, rollbacks, quotas, and on-call. Simpler platforms **shrink the operational surface**; they never erase operational responsibility.

## 8. When Kubernetes Starts Paying Off Clearly

Consider Kubernetes when concrete, recurring needs emerge:

- Multiple teams require standardized self-service deployments.
- Custom deploy scripts, policies, and permissions across dozens of workloads become unmanageable.
- Workloads demand custom scheduling, topology controls, GPUs/devices, or intricate job pipelines.
- Diverse workloads share compute pools and unified governance policies.
- CRDs, operators, admission controls, or fine-grained network policies exceed PaaS capabilities.
- Managed-platform quotas, costs, or runtime caps create measured bottlenecks.
- Multi-cluster or multi-environment consistency is an active business requirement.
- A platform team has capacity to manage nodes, clusters, IAM, networking, add-ons, and upgrades.
- Cross-team platform standardization carries a validated ROI.
- Managed platforms fail a critical hard constraint.

"We have more than five microservices" or "everyone uses it" is never valid proof.

## 9. High Availability Must Be Quantified

| Question | Required Answer |
|---|---|
| Permitted downtime? | Monthly/quarterly SLO and error budget |
| Which failures must be survived? | Process, VM, node, zone, or region |
| RTO? | Maximum time to restore service |
| RPO? | Maximum tolerable data loss |
| Failover mode? | Automatic, semi-automatic, or manual |
| Durable data? | DB replication, backups, restore verification |
| Routing? | LB health checks, DNS TTL, endpoint propagation |
| Business correctness? | Zero double charges, zero lost orders |

**A single VM** works if RTO permits rebuilding/restoring after a host failure. `Restart=always` offers zero protection when the physical host dies.

**Managed platforms** can provide multi-instance failover, yet verify that instances span independent failure domains, observe failure behavior, and check pricing tiers.

**Kubernetes** spreads Pods across nodes, yet three Pods on one node/zone—or all hitting one failing DB—still deliver zero HA. Replica counts never substitute for data architecture, topology, and fault testing.

### 9.1. Minimal Fault Tests

In safe environments: kill an instance; simulate VM/zone loss; inject DB timeouts; pause the broker briefly; push a broken release; revoke a test secret; restart services mid-workflow. Measure affected orders/users, recovery duration, and final business state.

## 10. Stateful Data Is Often Harder Than Orchestration

Many teams deploy stateless APIs on a PaaS or container service while offloading databases, caches, brokers, and object storage to managed services—dramatically cutting stateful operations toil.

Ask:

1. Who answers pages for full disks, replication lag, or DB failover?
2. Are backups restore-tested against real RPO/RTO?
3. Do apps rely on local sessions or local files blocking horizontal scaling?
4. Are schema migrations backward-compatible across rolling deploys?
5. Can data stay inside required regions, private networks, and security rules?
6. How does managed DB pricing compare to self-hosting once engineering hours and downtime risks are included?
7. Do cross-service workflows enforce idempotency, transactional outbox, and reconciliation?

Moving APIs to Kubernetes never forces moving PostgreSQL or Kafka into the same cluster. Using managed databases often reduces outage risk far more than picking a sophisticated orchestrator.

## 11. True Cost: Total Cost of Ownership (TCO)

Compare more than VM bills against cluster bills:

$$
TCO = C_{compute} + C_{network} + C_{storage} + C_{managed} + C_{tooling} + C_{labor} + C_{incident} + C_{migration}
$$

Cost components:

- Compute, memory, idle headroom, autoscaling baseline.
- Load balancers, public IPs, NAT/egress traffic, TLS/certificates.
- Databases, caches, brokers, storage, backups, restores, DR environments.
- Logs, metrics, traces, retention, and alerting.
- Registries, CI/CD, security scanning, build runners.
- Engineering hours for patching, upgrades, networking, IAM, and incidents.
- On-call overhead, training, runbooks, and routine maintenance.
- Downtime business losses and slowed feature delivery.
- Migration effort and running dual platforms in parallel.

### 11.1. Illustrative Monthly Comparison

| Cost Category (illustrative units/month) | Two VMs | Managed PaaS | New Kubernetes |
|---|---:|---:|---:|
| Compute / network / storage | 550 | 800 | 700 |
| Tooling / observability | 150 | 180 | 280 |
| Operational labor equivalent | 650 | 280 | 1,750 |
| Incident / maintenance reserve | 220 | 140 | 450 |
| **Total** | **1,570** | **1,400** | **3,180** |

This illustrates cost accounting—**not real vendor pricing**. Kubernetes can turn cheaper at large scale with a shared platform team pooling resources, while PaaS can get pricey under constant heavy load. Plug in real numbers and compare equal SLOs.

### 11.2. Sensitivity Analysis

Recalculate if peak traffic triples, deployments jump from 3 to 30 per week, or you must survive a full zone outage. If meeting stricter SLAs forces VMs to add multiple hosts, load balancers, replicated data, automation, and extra on-call staffing, VM TCO rises rapidly.

Never compare the cost of a single non-HA VM against multi-zone Kubernetes when their availability targets differ.

## 12. Weighted Decision Matrix

After filtering out options that fail hard constraints, score remaining criteria from §1–5§ and multiply by weights.

| Criterion | Illustrative Weight |
|---|---:|
| Meets SLO / recovery targets | 25 |
| 12-month TCO | 20 |
| Operability by existing team | 20 |
| Release / rollback & developer experience | 15 |
| Security / compliance | 10 |
| Growth / portability | 10 |
| **Total** | **100** |

Example scoring for a small team running stateless services:

| Option | SLO | TCO | Operations | Release | Security | Growth | Total / 500 |
|---|---:|---:|---:|---:|---:|---:|---:|
| VM + Compose | 3×25 | 4×20 | 3×20 | 2×15 | 3×10 | 2×10 | 295 |
| Managed containers | 4×25 | 4×20 | 5×20 | 4×15 | 4×10 | 4×10 | 420 |
| New Kubernetes | 4×25 | 2×20 | 2×20 | 4×15 | 4×10 | 5×10 | 330 |

Scores here are hypothetical to illustrate the method; real evaluations demand evidence, peer review, and sensitivity checks. If your company already operates a mature Kubernetes platform, Operations and TCO scores for Kubernetes rise significantly. **Never turn a scoring table into a mechanical substitute for engineering judgment.**

## 13. Designing a Proof of Concept to Validate

Run a scoped PoC on a representative workload slice:

1. Pick one DB-backed API, one queue worker, and an async path if applicable.
2. Set acceptance criteria: P99 latency, error rate, workflow completion, boot time, RTO, secret isolation, and rollback duration.
3. Stand up 1–2 viable platforms using identical artifacts and datasets.
4. Drive normal, peak, and spike traffic at realistic arrival rates.
5. Inject instance crashes, dependency timeouts, bad deploys, and restarts mid-flight.
6. Verify business invariants—not just HTTP `200`s.
7. Measure setup hours, deploy/rollback steps, runbook clarity, and debugging friction.
8. Inspect real bills/estimates including engineering labor and risk.
9. Document results, open uncertainties, and review triggers in an ADR.

You do not need a full production Kubernetes cluster just to confirm a managed PaaS meets your targets—keep PoCs strictly large enough to test key differentiators.

## 14. Simple `systemd` Deployment Example

An internal Java API with steady traffic and no autoscaling needs can run cleanly under `systemd`:

~~~ini
[Unit]
Description=Internal Orders API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=orders-api
Group=orders-api
WorkingDirectory=/opt/orders-api
ExecStart=/usr/bin/java -jar /opt/orders-api/orders-api.jar
Restart=on-failure
RestartSec=5
EnvironmentFile=/etc/orders-api/app.env
TimeoutStopSec=40
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
~~~

This unit file is illustrative. Provision dedicated OS accounts, artifact deployment, file permissions, environment management, and secret delivery; §EnvironmentFile§ must never be stored with plaintext secrets in Git. If the JVM deadlocks without exiting, `systemd` §Restart=on-failure§ will not notice—pair with a watchdog or health monitor where needed.

Add a reverse proxy with TLS, firewall rules, a managed DB, backups, metrics/logs, and scripted rollbacks. For single-host setups, explicitly document RTO on host loss; host-level HA requires redundancy or another tier.

## 15. Single-Host Docker Compose Example

~~~yaml
services:
  orders:
    image: registry.example.invalid/orders:1.4.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      SPRING_DATASOURCE_URL: "jdbc:postgresql://db:5432/orders"
      SPRING_DATASOURCE_USERNAME: "app"
      ORDERS_DB_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS http://localhost:8080/readyz > /dev/null"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 45s

  db:
    image: postgres:16
    restart: unless-stopped
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    volumes:
      - dbdata:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d orders"]
      interval: 10s
      timeout: 3s
      retries: 5

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  dbdata:
~~~

**Important caveats:**

- Image §orders:1.4.0§ is illustrative; supply a real immutable image.
- §ORDERS_DB_PASSWORD_FILE§ assumes explicit app contract: Spring Boot does not automatically convert arbitrary §*_PASSWORD_FILE§ env vars into DataSource passwords without explicit configuration/binding.
- The healthcheck uses §curl§, so the image must include `curl` or another healthcheck binary.
- §/readyz§ must be exposed by the app and reflect real readiness.
- Never commit secret files; enforce file permissions and rotation—Compose file secrets do not replace a secret manager.
- §dbdata§ is single-host storage needing separate backups/restore; volumes alone provide zero HA.
- §depends_on§ coordinates startup order only; it does not keep dependencies healthy at runtime.
- Binding §127.0.0.1§ exposes the API only on host loopback; external access requires a properly configured reverse proxy/TLS.
- Compose lacks multi-node rolling updates. Plan maintenance windows or alternate-instance traffic shifting during deploys.

### 15.1. When Does Compose Stop Fitting?

When single-host outages cannot cause downtime, multi-host autoscaling is needed, multi-team deployment policies emerge, complex network isolation is required, or custom failover scripts grow brittle, evaluate PaaS, managed containers, or an orchestrator. Never cobble together a homegrown control plane out of bash scripts just to avoid a managed service.

## 16. Managed Containers for Microservices Example

~~~text
External clients
    |
    v
Managed HTTPS ingress
    |
    +--> Order API: multiple managed instances
    |      +--> Managed relational database
    |      +--> Managed queue
    |
    +--> Payment API: multiple managed instances
    |      +--> PSP sandbox/production with scoped credentials
    |
    +--> Inventory API: multiple managed instances
    |
Managed queue --> Notification/Inventory workers
~~~

Potential benefits: independent per-API deploys, managed health checks, traffic routing/scaling, and minimal node upkeep. Verify via PoC:

- Region/zone spread and failure recovery.
- Secrets, workload identity, and private networking.
- Cold starts, max concurrency, job duration caps, and request timeouts.
- Graceful shutdown while draining queues/messages.
- Per-service quotas, rate limits, and egress pricing.
- Logging/tracing/metrics, RBAC, and retention.
- Revision deploys, traffic splitting/canaries, and rollbacks.
- Total cost across idle, steady, and spike profiles.

Managed platforms never replace transactional outboxes, idempotency, state machines, schema migrations, or reconciliation.

## 17. Production Readiness Does Not Depend on Kubernetes

| Capability | Required Evidence |
|---|---|
| Versioned artifacts | Exact running image digest/commit is queryable |
| CI/CD | Builds/tests/deploys run reproducibly without secret laptop scripts |
| Configuration | Single source of truth, validated per environment |
| Secrets | Zero hardcoding, scoped identities, rotation, audits |
| HTTPS / network | Minimal open routes, enforced ingress/egress controls |
| Health | Lifecycle-aligned startup, readiness, and liveness checks |
| Rollback | Rehearsed rollback of a bad release |
| Backup / restore | Tested restores with measured RPO/RTO |
| Observability | Logs, metrics, distributed traces, alerts, correlation IDs |
| Capacity | Load and spike tests verified at projected peak |
| Recovery | Fault tests and runbooks for host and dependency outages |
| Security updates | Assigned owner for OS, runtime, and base image patches |
| Compliance | Verified region, retention, encryption, and audit controls |

A VM or PaaS setup fulfilling every row can be production-ready within its scope. Conversely, a Kubernetes cluster lacking backups, secrets management, observability, and incident workflows is not production-ready.

## 18. CI/CD Can Be Simple and Still Safe

~~~mermaid
flowchart TD
    A[Commit] --> B[Build and unit tests]
    B --> C[Dependency and security scan]
    C --> D[Versioned artifact or image]
    D --> E[Integration and contract tests]
    E --> F[Deploy staging]
    F --> G[Smoke and load tests]
    G --> H[Approve revision]
    H --> I[Deploy production]
    I --> J{Business and technical SLI healthy?}
    J -->|Yes| K[Record release]
    J -->|No| L[Rollback / stop rollout]
~~~

On VM/Compose setups, idempotent deploy scripts pull pinned digests, inject configs, run controlled schema migrations, swap containers, wait for readiness, run smoke checks, log release metadata, and roll back on failure—with clear logs, exit codes, and secret redaction.

On PaaS, leverage revisioned deploys and traffic splitting/rollbacks while still running contract tests and tracking business metrics. Never bundle platform migrations with irreversible domain schema changes in one release.

## 19. Readiness, Liveness, and Graceful Shutdown

Even simple platforms must distinguish:

- **Startup:** Have configs, servers, and required resources initialized?
- **Readiness:** Should this instance receive new traffic?
- **Liveness:** Is the process wedged beyond self-recovery and needing a restart?
- **Shutdown:** On stop signals, does it drain in-flight requests/messages idempotently?

Restarting an entire fleet because a liveness check pings a briefly unavailable DB worsens outages everywhere. Letting a load balancer keep routing to a shutting-down instance causes `502`/`503` errors regardless of whether you run on Kubernetes or a PaaS.

### 19.1. Health Checks Do Not Equal Business Completion

Order API can return `202 Accepted` and stay healthy while Payment callbacks stall or Inventory events backlog. Monitor end-to-end workflow completion, stuck paid orders, queue lag, and compensations. **A green deploy never guarantees healthy business workflows.**

## 20. Scaling: Fix the Real Bottleneck Before Switching Platforms

When latency climbs and throughput plateaus, decompose where time goes:

- App CPU, memory, and throttling.
- DB connections, slow queries, locks, and disk I/O.
- Queue lag and hot partitions.
- Cache hit/miss rates and hot SKU/order contention.
- PSP/vendor quotas and network RTT.
- Retry amplification, timeout budgets, and request fan-out.
- Load-generator realism and arrival distributions.

If the database is the bottleneck, moving APIs from PaaS to Kubernetes against the same DB helps nothing—adding replicas can even spike connection and lock contention.

**Vertical scaling:** Bigger instances with minimal architecture change, bounded by hardware limits and single-host risk.

**Horizontal scaling:** Requires stateless runtimes or externalized state, load balancing, idempotency, cache/data consistency, and sufficient backend capacity.

**Autoscaling:** Measure total delay from scale trigger to ready capacity; slow cold starts can cause scale-out to miss short traffic spikes.

## 21. Portability and Vendor Lock-In

Kubernetes offers a standard API, yet real apps still couple to cloud IAM, load balancers, storage classes, managed DBs, DNS, networking, and observability. Using "standard YAML" does not guarantee one-click cloud portability.

PaaS platforms couple via provider specs too, yet standard container images, HTTP contracts, SQL interfaces, and externalized configs keep migration effort manageable. To control lock-in:

1. Inventory every proprietary API or managed service used.
2. Verify data exports and backups use restorable open formats.
3. Isolate business logic cleanly from infrastructure adapters.
4. Avoid over-engineered abstraction layers for hypothetical unscheduled migrations.
5. If multi-cloud is a genuine mandate, run a PoC migrating both app and data to measure effort.

**Measure portability by migration time and cost**, not marketing slogans.

## 22. Team Capabilities Are Part of the Architecture

Staffing questions to answer honestly:

- Who can restore a corrupted database at 2 a.m.?
- Who manages OS/cluster upgrades and security patches?
- Who debugs gateways, ingresses, DNS, certificates, and networking?
- How fast can a new engineer safely deploy and roll back?
- Is on-call coverage sustainable, or does one person hold all tribal knowledge?
- Are runbooks rehearsed and access permissions clearly scoped?
- Can engineers separate app bugs from infra bugs via traces and metrics?
- Is platform upkeep starving product feature delivery?

Kubernetes is not "bad" because it is complex—it demands corresponding skills and ownership. If your organization already runs a shared platform team, onboarding onto an existing cluster may beat rolling custom infra. Without a platform team, managed services are often safer and more economical.

## 23. Comparing Operational Risk Across Platforms

| Failure Mode | VM / Compose | Managed Platform | Kubernetes |
|---|---|---|---|
| Host failure | Needs redundancy / restore plan | Depends on provider / instance count | Needs topology spread and durable data layer |
| Process crash | `systemd` / runtime restart | Managed restart | Kubelet / controller restart |
| Bad config | Scripted / release rollback | Revision rollback per provider | Rollout undo / manifest revert |
| DB outage | App degrades / retries | App degrades / retries | App degrades / retries |
| Secret leak | Host / secret permissions | IAM / secret integration | IAM / RBAC / secret management |
| Network outage | Firewalls / proxies | Provider networking | CNI / `NetworkPolicy` / Ingress |
| Scaling shortfall | Manual / scripts | Quotas / autoscaling | HPA / node autoscaler / quotas |
| Operator error | Scripts and file permissions | Console / IAM roles | Cluster RBAC and controllers |

No platform eliminates common-mode failures. Three replicas sharing one revoked credential or one broken DB still fail together. Assess risk across **the entire business request path**, not just the compute host.

## 24. Quantitative Triggers to Revisit Platform Choice

Pre-define concrete review triggers, such as:

- P99 latency or error budgets breach due to **confirmed platform limits**.
- Peak load outgrows provider quotas with no SLA-compliant increase path.
- Managed platform bills exceed Kubernetes TCO even after accounting for staffing.
- Growing teams and workloads make ad-hoc scripts and policies unsustainable.
- Mandatory scheduling, network, or security requirements exceed PaaS capabilities.
- High release velocity causes frequent deployment errors on current tooling.
- High MTTD/MTTR traces to **missing platform capabilities** after fixing app observability.
- Multi-region or multi-cluster deployment becomes mandatory with dedicated budget.
- An approved business case justifies a shared internal self-service platform team.

Sample ADR trigger: "Re-evaluate if peak traffic exceeds 1,000 workflows/second for two consecutive quarters or managed platform spend exceeds projected optimized Kubernetes TCO by 30%." Numbers are illustrative templates.

**Triggers mandate data collection and review**—not an automatic knee-jerk order to "migrate to Kubernetes."

## 25. Staged Maturity Roadmap

### Stage A — Disciplined MVP

A monolith or a few APIs, managed DB, Compose/PaaS, versioned deployments, basic logging, authentication, backups, and baseline SLOs. Focus on validating the product.

### Stage B — Responsible Production

Add CI/CD, readiness/liveness probes, actionable alerts, restore-tested backups, tested rollbacks, secret rotation, load testing, incident runbooks, and clear on-call ownership.

### Stage C — Growing Services and Traffic

Add managed replicas, queues, caches, connection budgets, idempotency, distributed tracing, progressive delivery, data lifecycle management, and capacity planning.

### Stage D — Platform Engineering

Once ROI is proven, standardize deployment templates, IAM/policies, observability, FinOps, and self-service workflows. Kubernetes may power this platform—as a means, not an end.

### Stage E — Advanced Orchestration When Needed

Adopt multi-cluster, custom operators, service meshes, advanced scheduling, and cross-region governance selectively based on measured need, avoiding unused add-on bloat.

## 26. If You Decide to Migrate to Kubernetes

Never migrate every app, database, CI/CD pipeline, and schema in one big bang. De-risk incrementally:

1. Document the business case, hard constraints, and baseline TCO/SLOs.
2. Standardize immutable image digests, externalized configs, secrets, and health probes.
3. Decouple stateful data from local filesystems and evaluate managed DBs.
4. Design workload identity, ingress, egress, DNS, TLS, and RBAC.
5. Stand up a small cluster baseline with monitoring, security policies, upgrades, and backups.
6. Migrate one low-risk stateless service first.
7. Use canary traffic splitting where supported to compare old and new side by side.
8. Validate tail latency, fault recovery, business workflow correctness, and cost.
9. Preserve rollback paths, API/schema compatibility, and data consistency.
10. Migrate subsequent services only when evidence looks solid.
11. Train on-call staff, update incident runbooks, and clarify platform ownership.
12. Pause or adjust if expected benefits fail to materialize.

### 26.1. Commonly Overlooked Migration Costs

- New secret delivery and rotation mechanics.
- Cloud IAM / workload identity federation and auditing.
- Ingress routing, DNS, certificates, and private networking.
- Migration/transaction compatibility and cross-service workflow consistency.
- Altered health probe semantics and graceful shutdown timing.
- Retries, circuit breakers, and connection pool scaling across more replicas.
- Unified logs, metrics, tracing, and cost attribution.
- Base image patching, cluster upgrades, and supply chain policies.
- Incident drills, team training, and documentation updates.
- Running dual platforms in parallel during cutover and rollback windows.

Getting an app "running on a cluster" is only step one—not proof that the system operates better.

## 27. Illustrative Architecture Decision Record (ADR)

~~~markdown
# ADR: Deployment platform for checkout microservices
Status: Accepted
Date: 2026-11-12

## Context
- 6 stateless services, one managed DB, one managed queue
- Peak target: 250 requests/second
- One region; team of 4 engineers
- Need versioned deployment, TLS, secret isolation and rollback

## Options
A. Two VMs with Compose and load balancer
B. Managed container platform
C. Managed Kubernetes cluster

## Constraints
- Required region and private database access
- RTO and RPO must be measurable
- Payment side effects must be idempotent
- Alerts and audit are mandatory

## Decision
Choose B for the current release.

## Evidence
- Peak/load and dependency-failure PoC meet SLO
- Multi-instance recovery tested
- Secret/IAM integration confirmed
- 12-month TCO and on-call effort reviewed

## Tradeoffs
- Provider-specific deployment configuration
- Some long-running worker constraints

## Revisit when
- Quota or cost threshold is exceeded
- Custom scheduling/network policies become necessary
- Several teams need self-service platform operations
~~~

This is a **hypothetical decision template**, not a pre-approved project ADR. Good ADRs capture rationale, evidence, tradeoffs, owners, and revisit triggers so future engineers do not re-litigate preferences without new facts.

## 28. End-to-End Case Study: Which Platform for an Online Store?

### 28.1. Assumptions

The store runs Order API, Payment API, Inventory API, Notification Worker, and Admin API, plus a managed relational DB and managed queue in one region. Peak load is 300 RPS; four engineers handle both dev and ops; five deploys per week; critical APIs need two replicas and rollbacks within minutes. No GPU or specialized scheduling workloads exist.

### 28.2. Option A — VM + Compose

Easy to grasp with predictable costs, yet HA requires two hosts, an external LB, scripted deployment/routing, secret sync, and failover automation. Host-loss RTO and durable DB/queue integration need extra engineering.

### 28.3. Option B — Managed Containers

Supports independent deploys, multi-instance replicas, health-based routing, and integrated IAM/secrets where supported by the provider. The four-person team focuses on code and workflows. Requires a PoC confirming zone spread, private networking, cold starts, quotas, rollbacks, and costs.

### 28.4. Option C — Managed Kubernetes

Handles complex orchestration cleanly, yet the team lacks a dedicated cluster owner. Setup, `NetworkPolicy`, ingress, node lifecycles, upgrades, observability, and training impose significant upfront and ongoing overhead.

### 28.5. Hypothetical Outcome

If Option B passes all hard constraints, SLOs, and fault tests at lower TCO, select B with an ADR and clear revisit triggers. Two years later, with 60 services, multiple teams, specialized streaming/batch jobs, and a platform team, the evidence may swing toward Kubernetes. **The right choice depends on timing and measured evidence.**

## 29. Common Mistakes

1. "If we use containers, we must use Kubernetes." Those are separate decisions.
2. "Microservices require a cluster." Service count alone does not prove orchestration need.
3. "One VM is cheapest." Ignores labor, downtime, HA, and backup costs.
4. "Kubernetes guarantees HA automatically." DBs, zones, ingresses, data, and policies can still be single points of failure.
5. "Managed Kubernetes needs no operators." Add-ons, IAM, nodes, costs, and incidents still need owners.
6. "Managed platforms are always secure and compliant." Verify features per provider, region, tier, and policy.
7. "Pick whatever has the most features." Unused features still add complexity, config surface, and liability.
8. "Kubernetes will fix performance." DB, lock, and PSP bottlenecks remain unchanged.
9. "Kubernetes guarantees portability." Cloud add-ons and data services still create lock-in.
10. "Watch only API P95." Overlooks async workflows, stuck paid orders, and tail latency.
11. "Compose restart policies provide HA." Host crashes still take down every container.
12. "Skip CI/CD because it's one machine." Causes wrong-version deploys and missing rollbacks/audits.
13. "Migrate all services at once." Maximizes blast radius and obscures root causes.
14. "Switch platforms before profiling workloads." Yields no evidence of benefit.
15. "Set arbitrary service-count rules for adopting Kubernetes." Ignores traffic, team capacity, security, and SLOs.
16. "Stay on an outdated platform forever just for simplicity." Re-evaluate promptly when hard constraints shift.
17. "Fix brittle deploy scripts by writing more scripts." Adopting an appropriate managed service may be cleaner.
18. "Force every workload onto one platform at all costs." Fit platforms to workloads while weighing multi-platform overhead.

## 30. Practice Exercises

### Exercise A — Choosing a Platform for a Three-Person Team

Four services, 50 RPS average, 180 RPS peak, single region, managed DB, two deploys/week; SLO allows brief maintenance windows. Compare VM+Compose, managed containers, and Kubernetes across hard constraints, TCO, recovery, and on-call. Draft an ADR summary and three revisit triggers.

### Exercise B — When Does Kubernetes Win?

A company has 10 teams and 70 workloads spanning APIs, stream processors, GPU jobs, and CronJobs with strict network policies. A platform team exists, yet deployments sprawl across inconsistent VMs and PaaS accounts. Build a business case covering self-service, RBAC, policies, resource pooling, team overhead, and migration risk.

### Exercise C — Calculating TCO

Assume:
- VM: infra 600/month, ops labor 30 hours × 35/hour.
- PaaS: infra 1,000/month, ops labor 8 hours × 35/hour.
- K8s: infra 900/month, ops labor 45 hours × 35/hour, tooling 200/month.

Compute monthly totals and re-evaluate if PaaS compute rises 50%. If a single VM fails HA requirements, why can you not pick it as "best" despite the lowest price?

### Exercise D — Fault-Testing a Single VM

An owner claims "`restart: unless-stopped` gives zero downtime." Design tests for process crash, host failure, full disk, DB outage, and broken deploys, listing expected behavior and RTO. Propose minimal changes to achieve host-level HA.

### Exercise E — Finding the Real Bottleneck

A managed platform hits P99 smoothly at 200 RPS yet fails at 400 RPS; app CPU stays low while DB connection pools saturate and retries spike. Do you need Kubernetes? Outline an investigation covering transaction duration, query plans, pool budgets, DB quotas, retry amplification, and re-testing.

### Exercise F — Migration with Rollback

Order API moves from PaaS to Kubernetes due to new network policy mandates. Plan service identity, configs/secrets, ingress, canary splitting, event/schema compatibility, tracing, traffic rollback, and payment side-effect reconciliation.

### Exercise G — Writing a Decision Matrix

For a system of your choice, build a hard-constraints gate, weighted criteria table, scores, and supporting evidence. Flip two assumptions (stricter SLO, higher traffic, or smaller on-call staff) and explain whether the decision changes or holds.

## 31. Project Adoption Checklist

- [ ] Workflows, SLOs, RTO/RPO, and failure domains are documented.
- [ ] Average/peak traffic, concurrency, growth, and workload mix are quantified.
- [ ] Components are classified as stateless/stateful and API/worker/batch/stream/GPU.
- [ ] Security, residency, networking, compliance, and quota hard constraints are listed.
- [ ] At least one simpler option has been seriously evaluated.
- [ ] Every candidate option has been checked against all hard constraints.
- [ ] PoC covers load, crashes, failover, broken deploys, and rollbacks.
- [ ] Business invariants (such as zero double charges) are explicitly verified.
- [ ] TCO includes compute, tooling, labor, on-call, incidents, and migration.
- [ ] Owners are assigned for patching, upgrades, secret rotation, backups, and incidents.
- [ ] Artifacts/images pin versions, separate environment configs, and keep release records.
- [ ] Logs, metrics, traces, alerts, and actionable runbooks exist.
- [ ] DBs/queues have durable storage and restore-tested backups.
- [ ] Security/IAM and network boundaries are actively tested.
- [ ] ADR records tradeoffs, assumptions, and quantitative revisit triggers.
- [ ] Any migration is phased with tested rollbacks and data compatibility.

## 32. Conclusion

Kubernetes is a powerful engine for multi-node orchestration and platform engineering, yet it is not the mandatory destination for every containerized or microservices system. VMs, Docker Compose, PaaS, and managed container platforms remain completely sound choices whenever they satisfy your defined SLOs, security, recovery, scaling, deployment, and cost requirements.

Sound decisions come from **evidence about your workloads and operational team**: define hard constraints; test simpler options first; measure full TCO; verify fault recovery and business correctness; capture an ADR; and set explicit triggers to revisit when real needs evolve. **Keeping architecture simple is a disciplined engineering choice—as long as correctness and promised resilience remain proven.**
