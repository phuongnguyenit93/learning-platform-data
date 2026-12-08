# Service Templates and Essential Default Configurations

## 1. Objectives

When an organization has dozens or hundreds of Microservices, letting each team initialize applications, choose libraries, write Dockerfiles, configure logging, define health checks, and build CI/CD pipelines independently leads to familiar consequences:

- One service has tracing but fails to propagate trace context; another logs plain text that cannot be searched by request.
- One service enables HTTPS, timeouts, and proper secret management; another accidentally runs development configs in production.
- Teams name metrics, routes, API errors, and environments differently, making dashboards and on-call inconsistent.
- The same security or dependency issue has to be patched separately across dozens of repositories.
- New hires spend days just setting up a skeleton, deploying an environment, and figuring out where documentation lives.
- A release passes CI but lacks readiness probes, graceful shutdown, or rollback, causing outages in production.

A **service template** is a starter skeleton and default contract that helps development teams create new services along a platform-supported **golden path**: including repository structure, runtime configuration, observability, testing, security, deployment, and ownership information right from the start.

A good template does not turn every service into a rigid clone. It provides **safe, verifiable defaults that are easy to customize within clear boundaries**, allowing product teams to focus on business logic instead of repeating platform work.

After this lesson, the reader will be able to:

1. Distinguish service templates, scaffolds, starters/libraries, and self-service platforms.
2. Identify configurations that should be org-wide mandatory, derived from actual workloads, or optional.
3. Design a Java/Spring Boot skeleton for an HTTP service or message consumer.
4. Establish standards for APIs, validation, errors, idempotency, and data ownership.
5. Standardize environment configuration, secret management, and identity.
6. Build logs, metrics, distributed traces, SLI/SLOs, probes, and runbooks into defaults.
7. Design containers, Kubernetes manifests, autoscaling, rollouts, and graceful shutdown.
8. Build CI/CD with testing, security checks, provenance, policy, and rollback.
9. Govern template versioning, ownership, exceptions, and upgrade paths for generated services.
10. Evaluate platform effectiveness via service creation time, reliability, and maintenance effort.

The context is Software Design, System Architecture, and Microservices, with examples primarily in Java/Spring Boot, containers, and Kubernetes. The YAML/Java/Dockerfile snippets below are **illustrative patterns** that must be adapted and tested against actual framework versions, platforms, security policies, and real traffic before running in production.

## 2. How Is a Service Template Different from a Sample App?

A demo repository usually shows how to run a Hello World endpoint. A service template must address the **long-term lifecycle** of a service.

| Component | Role | Example |
|---|---|---|
| Template/scaffold | Create a new repository and populate names/metadata | catalog-service with Maven, src, deploy, docs |
| Starter/library | Package shared code so services can update via dependency versions | HTTP client defaults, logging/tracing config |
| Platform capability | Centrally operated platform service | Kubernetes, secret manager, API Gateway, telemetry backend |
| Golden path | Recommended and supported end-to-end workflow | Create → build → test → deploy → observe → operate |
| Policy/guardrail | Mandatory boundary or check | No root containers, no hardcoded secrets |
| Service catalog | Centralize metadata and ownership | Owner, repository, runbook, SLO, tier |
| Reference implementation | Runnable example illustrating contracts | HTTP service with a sample consumer |

Copying all logging, retry, and security code into every repo makes later fixes painful as copies diverge. Templates belong to **initial scaffolding and repo-creation decisions**. Logic that needs fleet-wide updates usually belongs in **versioned libraries/starters** or centrally operated platform mechanisms.

Conversely, an oversized starter that auto-wires every dependency, filter, and annotation makes services hard to understand and upgrade. Prefer **small, single-purpose modules with explicit configuration and documentation**.

## 3. Principles of a Golden Path

A good golden path typically has these properties:

- **Easier to follow than to bypass:** a few steps produce a running, deployable service with telemetry.
- **Secure by default:** no dangerous debug endpoints enabled or secrets in code.
- **Observable by default:** includes metrics, logs, traces, health checks, and deployment metadata.
- **Operable by default:** includes ownership, alerts, runbook, rollout/rollback, and capacity baseline.
- **Clear boundaries:** API/data contracts and access permissions are defined.
- **Escape hatch available:** special workloads can pick alternative configs through a transparent exception process.
- **Self-serviceable:** application teams do not have to file multiple tickets to create a basic service.
- **Upgrade path:** when templates/starters evolve, services can receive fixes without rewriting projects.
- **Measured by outcomes:** reduces repo creation/deployment time, misconfigurations, and recurring incidents.

**A golden path is not an absolute rule forcing every service to use the same database or autoscaling strategy.** Workload-dependent defaults must be tied to a service profile.

## 4. Categorizing Defaults: Mandatory, Workload-Dependent, Optional

Separate these three tiers to avoid turning the template into a burden.

| Tier | Examples | Governance approach |
|---|---|---|
| **Mandatory / guardrail** | Owner, no hardcoded secrets, non-root container, tracing correlation, artifact provenance, vulnerability checks | Enforced in pipelines and policy; exceptions require approval |
| **By service profile** | HPA target, resource requests, DB pool, retry policy, queue concurrency, SLO thresholds | Starting values that must be tuned to the workload |
| **Optional / opt-in** | Scheduler, Kafka consumer, cache, search, batch processing, gRPC, GraphQL | Added only when a real business need exists |

For example, a **request timeout** must exist in every service calling a dependency, but 500 ms vs. 3 seconds cannot be applied blindly everywhere. It must be budgeted according to end-to-end deadlines and dependency behavior.

A template should avoid two extremes: leaving all configs blank so teams guess, or embedding hundreds of options into every new repo so nobody understands what is active.

## 5. Minimum Metadata Before Creating a Service

The scaffold needs certain information at creation time rather than guessing from the repository name:

| Field | Example | Purpose |
|---|---|---|
| service_name | catalog-service | Stable logical name for catalog/telemetry |
| domain | product-catalog | Business context |
| team_owner | catalog-team | Accountable team |
| operational_tier | tier-2 | Operational requirements per policy |
| runtime_profile | java-http | Workload-appropriate default set |
| repository | org/catalog-service | Source code location |
| api_style | rest | Communication style |
| data_store | postgres | Enable only needed dependencies |
| environment_targets | dev, staging, production | Managed environments |
| contact/on_call | on-call group handle | Incident coordination |
| data_classification | internal | Access control, retention |
| cost_center | product-platform | Cost management if used by org |

The metric `service.name`, container image, repository, Kubernetes labels, service catalog, and dashboards must all point to the **same service identity**. Never let the catalog call it `catalog-service`, traces call it `inventory-api`, and deployments call it `product-backend` due to copy-paste.

The display name can differ from the technical name, but the mapping must be explicit.

## 6. Sample Repository Structure

A Java/Spring Boot service can start with:

~~~text
catalog-service/
├── README.md
├── pom.xml
├── mvnw
├── .mvn/
├── .gitignore
├── .editorconfig
├── .dockerignore
├── Dockerfile
├── .github/
│   ├── workflows/
│   │   ├── ci.yml
│   │   └── release.yml
│   └── CODEOWNERS
├── src/
│   ├── main/
│   │   ├── java/com/example/catalog/
│   │   │   ├── CatalogApplication.java
│   │   │   ├── api/
│   │   │   ├── application/
│   │   │   ├── domain/
│   │   │   ├── infrastructure/
│   │   │   └── configuration/
│   │   └── resources/
│   │       ├── application.yaml
│   │       ├── db/migration/
│   │       └── logback-spring.xml
│   └── test/
│       ├── java/
│       └── resources/
├── deploy/
│   ├── base/
│   │   ├── deployment.yaml
│   │   ├── service.yaml
│   │   ├── hpa.yaml
│   │   └── kustomization.yaml
│   └── overlays/
│       ├── dev/
│       ├── staging/
│       └── production/
├── api/
│   └── openapi.yaml
├── docs/
│   ├── architecture.md
│   ├── runbook.md
│   ├── operations.md
│   ├── decisions/
│   └── slos.md
└── scripts/
    ├── local-up.sh
    └── smoke-test.sh
~~~

Gradle, Helm, or a monorepo can be used if standardized by the organization. Avoid generating both Maven and Gradle, Helm and Kustomize, or multiple CI providers for one service. **One working default path** beats multiple nearly identical config sets.

### 6.1. Code Layering

- **api:** controllers, request/response DTOs, validation, error mapping, API contracts.
- **application:** use cases, transaction boundaries, orchestration.
- **domain:** entities/value objects, invariants, business policies.
- **infrastructure:** persistence adapters, HTTP clients, messaging, cache.
- **configuration:** wiring, settings validation, telemetry, and security.

This layering is not mandatory for every tiny service, but it keeps domain code decoupled from frameworks/HTTP/DB and makes testing easier. Avoid creating dozens of abstract classes solely to match a diagram.

## 7. Selecting a Service Profile Before Generating Configs

A template can offer multiple profiles:

| Profile | Purpose | Notable defaults |
|---|---|---|
| java-http | User-facing REST/gRPC API | Readiness, timeouts, HTTP metrics, request validation |
| java-worker | Queue consumer | Ack/retry/DLQ, idempotency, shutdown drain |
| java-scheduler | Periodic task | Concurrency/leader election, job history |
| java-batch | Finite batch job | Checkpoints, retries, deadline, Job controller |
| java-streaming | Stateful stream processing | Lag, partition ownership, checkpoint/recovery |
| java-library | Shared library | No Deployment generated, API compatibility checks |
| gateway-adapter | Third-party integration | Quota, circuit breaker, credential rotation |

Do not force a worker to share the same probes, HTTP port, HPA CPU target, and routing as an API. Likewise, do not enable Kafka/PostgreSQL/Redis by default if the service does not use them. Every extra component adds operational cost and security surface.

## 8. Application Configuration: Externalized, Typed, and Validated Early

Environment-specific configuration should come from the runtime environment, config service, Kubernetes ConfigMap, or secret manager instead of being hardcoded.

Common configuration groups:

- Service identity and environment.
- HTTP port, server timeouts, graceful shutdown.
- Dependency endpoints and connection pools.
- Retry/backoff/circuit breaker/bulkhead settings.
- Metrics/traces/log sampling.
- Database pool/migration settings, if applicable.
- Feature flags, rollout cohorts.
- Non-sensitive business constraints.
- Secrets and credentials strictly via secure channels.

Example `application.yaml` for an HTTP profile:

~~~yaml
spring:
  application:
    name: catalog-service
  lifecycle:
    timeout-per-shutdown-phase: 25s
  threads:
    virtual:
      enabled: false

server:
  port: 8080
  shutdown: graceful

management:
  server:
    port: 8081
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus

app:
  http:
    upstream-connect-timeout: 500ms
    upstream-response-timeout: 2s
  pagination:
    max-page-size: 100
~~~

This is a sample configuration. Property names, virtual thread support, and actuator endpoints depend on the Spring Boot version/dependencies; unverified properties in the target runtime must be confirmed before production. Never expose all management endpoints to the Internet.

### 8.1. Typed Configuration

One way to avoid scattering magic strings in code is binding to configuration objects:

~~~java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

@Validated
@ConfigurationProperties(prefix = "app.http")
public record UpstreamHttpProperties(
    @NotNull Duration upstreamConnectTimeout,
    @NotNull Duration upstreamResponseTimeout
) {}

@Validated
@ConfigurationProperties(prefix = "app.pagination")
public record PaginationProperties(
    @Min(1) @Max(1000) int maxPageSize
) {}
~~~

Enable configuration properties scanning/binding per project setup. For unbound properties or invalid values, **fail fast at startup** so the service does not run with dangerous defaults unknown to operators.

Do not bypass config governance by setting an empty default for a secret and letting the service continue running with undefined permissions.

### 8.2. Configuration Precedence Model

Clearly specify which sources can override others, for example:

~~~text
Artifact defaults (safe, no secrets)
          |
          v
Environment config / ConfigMap
          |
          v
Secret manager / mounted secret
          |
          v
Documented rollout-specific overrides
~~~

Frameworks have their own precedence rules; document the actual order and avoid mixing command-line flags, system properties, and files in ways that are hard to trace. Every production config change should have an audit record/config revision; code version might stay unchanged while behavior changes significantly.

## 9. Secret Management: Never Default to Static Secrets

Values like DB passwords, API tokens, private keys, signing secrets, or OAuth client secrets must never be placed in:

- `application.yaml` committed to Git.
- Dockerfiles with `ENV` containing secrets.
- CI logs or public artifact metadata.
- URL query parameters.
- Exception messages and structured logs.
- Kubernetes ConfigMaps without proper access controls.
- Documentation examples containing real secrets.

A default approach:

1. The source of secrets is a secret manager or org-integrated mechanism.
2. Services run with least-privilege workload identities/service accounts.
3. Secrets are injected via file mounts or approved mechanisms.
4. Versioning/rotation policies and reload/restart capabilities are in place.
5. Read permissions are granted only to the required namespace/workload.
6. Logs and traces redact sensitive data.
7. Production has no fallback to development credentials.

Kubernetes Secrets do not by default guarantee encryption at rest or least privilege; that depends on cluster config, RBAC, KMS, and processes. Templates should use the platform's secret integration rather than asking each team to invent one.

## 10. Authentication and Authorization Must Have Clear Boundaries

A service needs to know **who the caller is** and **whether they are allowed to perform the action on the specific resource**.

- Authentication: verify principal, workload identity, or token.
- Authorization: enforce scopes/roles, tenant boundaries, and resource-level rules.
- Service-to-service: prefer workload identity/mTLS or tokens with appropriate audience/scopes per platform.
- User-facing: authenticate via gateway/identity provider, though the data-owning service must still enforce business permissions.
- Audit: log permission denials with controlled IDs, never raw tokens.

**Gateway authentication does not replace authorization at the data-owning service.** For example, `GET /orders/123` must verify that order belongs to the authorized principal/tenant, not just check for a valid JWT.

Essential defaults:

- Deny by default for non-public routes.
- Explicitly declared list of public endpoints.
- Token validation checking issuer, audience, expiry, and signature per contract.
- Never trust client-supplied `X-User-Id` or `X-Tenant-Id` headers unless cryptographically signed/verified by a trusted gateway per architecture.
- Mechanisms separating service identity from end-user identity.
- Resource-level and tenant-level access checks.
- Do not rely solely on route-name authorization when domain policies are complex.
- Security tests for 401/403, tenant isolation, and direct object access.

Templates cannot guess all business rules, so provide **extension points for domain policies** and test helpers rather than hardcoding an all-powerful `ADMIN` role.

## 11. API Contracts: Consistent Without Impoverishing Business Semantics

An HTTP API template should provide:

- OpenAPI specification and versioning path.
- Route naming and HTTP semantics.
- Request validation at the boundary.
- Unified response/error contract.
- Correlation/request IDs and trace context.
- Bounded pagination/filtering/sorting.
- Deadlines/timeouts and payload size limits.
- Support for idempotent requests where needed.
- Compatibility rules and deprecation processes.
- Contract and schema tests.

### 11.1. Use HTTP Status Codes Properly

Examples:

| Code | Typical meaning | Notes |
|---|---|---|
| 200 | Successful query/update with body | Do not substitute for all business outcomes |
| 201 | Resource created | Can include Location header |
| 202 | Accepted for async processing | Does not mean the job is finished |
| 204 | Success with no body | Do not send a dummy body |
| 400 | Invalid input syntax/semantics | Describe the error clearly |
| 401 | Missing/invalid authentication | Do not leak tokens |
| 403 | Known principal with insufficient permissions | Do not disclose sensitive resources |
| 404 | Resource not found or hidden per policy | Must be consistent |
| 409 | Conflict with current state | E.g., stale version update |
| 422 | Syntactically valid content cannot be processed | Per API contract |
| 429 | Rate limit exceeded | Can include Retry-After |
| 500 | Unexpected server error | Include error correlation |
| 503 | Temporarily unavailable | Never mask as HTTP 200 |

A template can support Problem Details for HTTP errors, rather than collapsing all domain errors into a generic 500.

### 11.2. Example Problem Response

~~~json
{
  "type": "https://api.example.invalid/problems/invalid-page-size",
  "title": "Invalid page size",
  "status": 400,
  "detail": "pageSize must be between 1 and 100",
  "instance": "/catalog/items",
  "traceId": "example-trace-id"
}
~~~

`traceId` is an illustrative extension field, not a mandatory standard field of Problem Details. Never include stack traces, SQL statements, or credentials in production response bodies.

### 11.3. Validation at the Boundary

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record CreateCatalogItemRequest(
    @NotBlank String sku,
    @NotBlank String displayName,
    @Min(0) @Max(1000000000) long priceMinor
) {}
~~~

Basic validation protects input shape/ranges. The domain layer must still enforce invariants such as SKU uniqueness, valid currency, operation permissions, and state transitions. Monetary amounts should use explicit unit types (minor units/Decimal per contract), never arbitrary floats.

## 12. Pagination and Resource Protection

A default should cap the amount of data returned:

~~~text
GET /catalog/items?pageSize=50&cursor=opaque-token
~~~

Recommendations:

- Documented maximum page size limit.
- Cursor-based pagination suits large/frequently changing datasets when properly designed.
- Ensure stable ordering and verify cursors cannot bypass tenant boundaries.
- Reject sorting by arbitrary fields if it causes unindexed queries.
- Query timeouts, body sizes, and search complexity must be budgeted.
- For large exports, use asynchronous jobs and object storage rather than holding an HTTP request open for minutes.

Never default to returning an entire table when no limit is passed. An API that starts with 100 rows can grow to millions over a few years.

## 13. Idempotency and Transactional Correctness

`POST` is not inherently idempotent. In distributed systems, a client timeout can occur **after the server commits successfully but before the client receives the response**. When the client retries, the same operation could execute twice.

For order creation or payment operations, the template should guide idempotency key support:

~~~text
Client:
  POST /orders
  Idempotency-Key: 9bd6-example

Service:
  1. Authenticate caller and scope
  2. Check key within tenant/principal scope
  3. Verify payload fingerprint if key already exists
  4. If already completed, return the appropriate stored result
  5. If absent, execute the transaction once
  6. Persist result/commit per design
~~~

Define key TTL, uniqueness scope, behavior for concurrent requests with the same key, and policy when the payload differs. Never treat a simple Redis `SET` as sufficient duplicate prevention for all financial operations.

**Transaction boundaries** belong to the use case. Never let a template wrap all HTTP requests in a database transaction, as that can hold DB connections open across external dependency calls.

## 14. Dependency Call Defaults: Timeouts and Deadlines

One of the most common omissions in new services is an HTTP client lacking sensible timeouts. When a dependency slows down, waiting requests pile up until thread pools, connection pools, or memory are exhausted.

Every outbound client should define:

- Connect timeout.
- Response/read timeout.
- Overall request deadline.
- Connection pool max/idle timeouts.
- Concurrency/bulkhead limit.
- Retry policy by operation and failure class.
- Per-dependency metrics: latency, errors, retries, active/waiting connections.
- Correlation/tracing context and propagation policy.
- TLS/server identity verification as required.

Example:

~~~text
End-to-end request deadline: 2000 ms

Gateway overhead:            100 ms
Checkout local work:         200 ms
Inventory dependency:        300 ms
Payment dependency:          800 ms
Order persistence:           300 ms
Reserve buffer:              300 ms
~~~

This is an illustrative budget for an ideal sequential path; parallel steps and tail latency distributions must be factored in. **Never set a 5-second timeout at every hop when the outer request only allows 2 seconds.**

### 14.1. Bounded Retries

Do not retry infinitely, and do not retry all 4xx errors. Example policy for an idempotent request:

~~~text
maxAttempts: 2
initialBackoff: 100 ms
backoffMultiplier: 2
jitter: enabled
retryable: transient connect timeout or 503 per contract
notRetryable: input validation, 401, 403, 409 per business semantics
deadline: sufficient budget must remain before retrying
~~~

The policy must follow the dependency's contract. HTTP 429 may include `Retry-After` and quota constraints to respect; immediate retries can worsen an outage. For operations with side effects, ensure idempotency before retrying.

### 14.2. Avoiding Retry Amplification

If Gateway, Checkout, and Payment each retry 3 times, in the worst case a single request can trigger a cascade of attempts at the final dependency. Templates should guide retrying **at the single layer with the fullest context**, using deadline propagation and shared retry budgets where feasible.

### 14.3. Circuit Breakers, Bulkheads, and Rate Limiting

These mechanisms limit blast radius:

- Circuit breakers stop calling heavily failing dependencies.
- Bulkheads cap concurrent work so one dependency cannot consume all resources.
- Rate limiting protects both the service and upstream quotas.
- Load shedding rejects or degrades work under overload in a controlled manner.
- Fallbacks only when semantics are safe.

Never auto-enable fake-data fallbacks for Payment or Inventory. Fallbacks must be decided by the domain owner, tested, and documented with quality degradation expectations.

## 15. Structured Logging: Searchable Records

A template should output structured logs (e.g., JSON) with consistent field names:

~~~json
{
  "timestamp": "2026-11-12T07:20:00Z",
  "level": "ERROR",
  "service": "catalog-service",
  "serviceVersion": "2.1.0",
  "environment": "production",
  "region": "region-a",
  "traceId": "example-trace-id",
  "spanId": "example-span-id",
  "operation": "catalog.get-item",
  "errorClass": "DependencyTimeout",
  "message": "Inventory lookup timed out"
}
~~~

Example values do not represent a real event log.

Principles:

- UTC or timezone-aware timestamps with a unified format.
- Avoid manually passing trace IDs in every log statement if loggers/collectors extract them from MDC/context.
- Use stable error codes/classes instead of relying solely on text messages.
- Never log passwords, tokens, cookies, card data, or personal payloads.
- Configure log levels per environment and feature; avoid leaving production at `DEBUG` indefinitely.
- Apply log sampling/rate limiting for repetitive errors that spike log volume and cost.
- Never swallow exceptions silently; avoid logging the same exception five times across layers.
- Never use user IDs or order IDs as metric labels, though a controlled correlation ID may appear in logs per policy.
- Enforce retention, access control, and auditing in the logging backend.

Templates can include middleware that automatically attaches service/version/request outcome and a structured exception mapper, while business messages are authored by service teams.

## 16. Distributed Tracing as an Architectural Default

A request may traverse:

~~~text
Client -> Gateway -> Catalog -> Pricing -> Inventory
                          |
                          +----> Database
~~~

If trace context is not propagated, operators end up with disconnected spans. Integrate the appropriate OpenTelemetry SDK/agent and verify:

- Inbound `SERVER` spans.
- Outbound HTTP/gRPC `CLIENT` spans.
- Database/messaging spans where appropriate.
- W3C Trace Context propagation for HTTP if chosen as the standard.
- Context propagation across async executors, reactive flows, or messaging.
- `service.name`, `service.version`, and environment metadata.
- Sampling policies and exporter/collector health.
- Stable span attributes/operation names free of dynamic IDs.
- Span events for transaction milestones, retries, or relevant queue waits.

Example environment configuration:

~~~text
OTEL_SERVICE_NAME=catalog-service
OTEL_RESOURCE_ATTRIBUTES=service.version=2.1.0,deployment.environment.name=production
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.1
~~~

These variables illustrate one way to configure OpenTelemetry; verify the actual agent/SDK, sampling policy, and endpoint. A 0.1 ratio is not right for every app: low-traffic services or incident tracing may need different sampling, combined with tail sampling where supported.

Do not create custom spans for every loop iteration or item, which adds overhead and cost. Traces should illuminate the critical path, not duplicate every log line.

## 17. Metrics and SLI/SLO: Measuring Outcomes Instead of Just CPU

An HTTP template should typically include core metrics:

| Category | Suggested metric/definition | Question |
|---|---|---|
| Request traffic | RPS per route template | How many requests are arriving? |
| HTTP reliability | 5xx/timeouts/non-contract response ratio | Are technical failures occurring? |
| Latency | Histogram by route/status | How are p50/p95/p99 changing? |
| Saturation | CPU, memory, thread/connection pools | Are limits being approached? |
| Dependency | Client calls, latency, retries, 429s | Which service is causing slowdowns? |
| Messaging | Consumer lag, queue age, redeliveries | Are jobs falling behind? |
| Business correctness | Ratio of correctly completed use cases | Are results wrong despite HTTP 200? |
| Runtime | GC pauses, JVM heap, restarts | Are there runtime issues? |

Prometheus metric labels must have bounded cardinality: service, environment, route template, method, status class, dependency. **Never put `userId`, `orderId`, raw URLs, timestamps, or `traceId` into metric labels** due to cardinality explosion and data exposure risks.

### 17.1. PromQL Examples

Assuming a Spring/Micrometer exporter provides a classic histogram `http_server_requests_seconds` with labels `job` and `status`. Metric/label names must be adjusted to match the actual exporter.

Request rate:

~~~promql
sum(rate(http_server_requests_seconds_count{job="catalog-service"}[5m]))
~~~

5xx ratio:

~~~promql
sum(rate(http_server_requests_seconds_count{
  job="catalog-service",status=~"5.."
}[5m]))
/
sum(rate(http_server_requests_seconds_count{job="catalog-service"}[5m]))
~~~

p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{job="catalog-service"}[5m])
  )
)
~~~

A zero denominator or missing series does not mean "zero errors". When using native histograms or different metric naming, query syntax changes; templates should provide dashboards aligned with the metrics actually emitted by the app.

### 17.2. Do Not Define Identical SLOs for Every Service

Example for an interactive endpoint:

~~~text
SLI: ratio of valid GET /catalog/items returning correct results under 500 ms.
SLO: 99% good requests over 28 days.
~~~

For a queue worker, the SLI should be the ratio of jobs completed within deadline and with correct results, not merely fast HTTP 202 enqueuing.

Templates should require the service owner to fill in SLIs/SLOs and impact tiers, providing dashboard/runbook skeletons; never lock in a hard 500 ms p95 for every system.

## 18. Health Probes: Startup, Readiness, Liveness

Health checks need consistent semantics:

**Startup probe:** whether the application has finished starting up; useful for Java services with long cold starts.

**Readiness probe:** whether the instance is ready to accept new requests. When not ready, the load balancer should not route requests to the Pod.

**Liveness probe:** whether the process is severely stuck and needs restarting. Should not hard-depend on all external dependencies, avoiding restart storms when a database or shared provider suffers an outage.

Example Actuator configuration (may vary by framework version):

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

Exact readiness/liveness paths depend on actuator paths and the management port. If the management port differs from the application port, checking readiness on the management port may miss an app listener failure; consider exposing a probe endpoint on the app port or an appropriate complementary check.

Never turn readiness into an integration test calling every downstream service every few seconds. Hundreds of Pods could simultaneously hammer a degraded dependency. Readiness should reflect whether the service can serve requests **safely per its contract**.

## 19. Graceful Shutdown So Deploys/Scaling Don't Drop Work

When Kubernetes terminates a Pod, the system must drain requests away from the Pod and wait for in-flight work to finish or cancel cleanly.

~~~text
SIGTERM / termination begins
          |
          v
Stop accepting new requests/jobs
          |
          v
Load balancer/queue coordinator updates routing
          |
          v
Drain in-flight requests / complete or checkpoint jobs
          |
          v
Flush telemetry and close pools/resources
          |
          v
Process exits before grace period
~~~

Factors to verify:

- Adequate `terminationGracePeriodSeconds`.
- Spring graceful shutdown and phase timeout.
- HTTP keep-alive/HTTP2, gRPC streams, or WebSockets.
- Message ack only after successful processing per semantics.
- Bounded in-flight jobs and checkpoint/resume for long jobs.
- Avoid closing connection pools before the last request completes.
- Readiness propagation and endpoint removal from routers can have delay.
- Shutdown does not lose data or trigger duplicate side effects.

Adding a fixed few-second sleep may help one edge case, but does not replace proper drain design and real testing.

## 20. Containers: Small, Immutable, and Non-Root Images

A sample Dockerfile from a pre-built JAR artifact:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app

COPY target/catalog-service.jar /app/app.jar

USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This example illustrates principles; image tags and artifact paths must match the real build. Production should pin base image digests, patch CVEs, generate SBOMs, enable image signing/provenance, and build in trusted CI.

Defaults:

- Do not run as root unless strictly needed.
- Never bake secrets into images or build args stored in layers.
- Exclude package managers/shells from runtime images if safely removable.
- Include `.dockerignore` to avoid sending `target`, `.git`, secrets, or unrelated data.
- Expose only strictly necessary ports.
- Graceful shutdown on `SIGTERM`.
- Reproducible/traceable build artifacts per policy.
- Separate runtime and build environments.
- Use a read-only root filesystem if the app tolerates it, mounting required tmp dirs.
- Minimal capabilities, seccomp/AppArmor per cluster policy.
- Do not mandate one specific runtime image for every language/workload.

Non-root users need read permissions on the JAR and temp directory if used by the runtime; configure filesystem permissions properly so Pods don't crash on startup.

## 21. Sample Kubernetes Deployment

A starter Deployment can embed key operational guardrails:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  labels:
    app.kubernetes.io/name: catalog-service
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog-service
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog-service
        app.kubernetes.io/version: "2.1.0"
    spec:
      terminationGracePeriodSeconds: 40
      serviceAccountName: catalog-service
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: catalog-service
          image: registry.example.invalid/catalog-service:2.1.0
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 8081
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 10
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
~~~

This YAML is only an illustrative Deployment fragment and is insufficient to apply without a service account, cluster policy, artifact, and management port config. Runtimes using temporary files must be given a writable volume when `readOnlyRootFilesystem` is enabled. CPU/memory values are starting points, not load-tested capacity.

Additions to consider:

- Service and Gateway/Ingress routing.
- ConfigMap/Secret references per policy.
- PodDisruptionBudget for critical services.
- Topology spread to avoid concentrating Pods on one node/AZ.
- HPA/VPA per workload profile.
- NetworkPolicy for minimal ingress/egress.
- ServiceMonitor/PodMonitor or collector scraping per platform.
- External secret injection and workload identity.
- ResourceQuota/LimitRange and namespace governance.

Do not cram all Kubernetes configs into one hard-to-maintain Deployment file. Separate base and environment overlays to avoid drift between staging and production.

## 22. Services and Network Policies

An internal Service might look like:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-service
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: catalog-service
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Only services needing public Internet exposure should have a public Gateway/Ingress and explicit policy. Admin APIs, actuators, or databases must not be publicly exposed by default.

NetworkPolicy can restrict ingress/egress directions, though enforcement depends on the CNI and cluster configuration. A "deny all" rule that forgets to allow DNS, telemetry, secret managers, or valid dependencies can prevent a service from starting. Provide tested policy profiles rather than distributing a "security" YAML whose enforcement is unverified.

### 22.1. TLS and Service Identity

Defaults can include TLS from edge to ingress and mTLS for service-to-service when supported by the platform and warranted by risk. Transport encryption alone is not enough: verify peer identity, rotate certificates, and enforce authorization.

Never hardcode disabling certificate verification in HTTP clients to make dev run faster. Trust store overrides should be governed per environment.

## 23. Resource Requests, Limits, and Autoscaling

Templates can provide a **resource baseline** so the scheduler can place Pods, while requiring service teams to calibrate via load testing and workload characteristics.

For example, a CPU-bound API and an I/O-bound API may need different scaling signals:

| Workload | Scaling signal to watch | Limits to check |
|---|---|---|
| HTTP CPU-heavy | CPU utilization vs. requests, RPS/Pod | CPU throttling, startup time |
| HTTP I/O-bound | In-flight requests, concurrency, RPS/Pod | DB/provider quotas, connection pools |
| Queue consumer | Queue depth, oldest age, processing rate | Partition count, idempotency, DLQ |
| Long-lived connections | Active sessions, memory, concurrency | Sticky sessions, drain |
| Batch | Remaining work, deadline, throughput/worker | Shared dependency quota |
| Stateful service | Workload-specific, with suitable controller | Quorum/storage consistency |

Example HPA with CPU as a starting signal for a suitable API:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-service-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-service
  minReplicas: 3
  maxReplicas: 15
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
~~~

65% CPU, min 3, and max 15 are examples, not universal values. Adding Pods does not fix a bottlenecked dependency and will increase DB connections or provider requests. Measure SLOs and capacity end-to-end.

### 23.1. PodDisruptionBudget

PDB helps limit voluntary disruptions under Kubernetes policies, such as node maintenance. It does **not** guarantee immunity from all outages or arbitrary deletion/rollout operations. Understand how PDB, rolling updates, `maxUnavailable`, and cluster capacity interact.

### 23.2. Multi-Zone Placement

Critical services may need topology spread constraints or anti-affinity so replicas are not all placed on one node/failure domain. However, overly rigid constraints when a cluster lacks nodes can leave Pods `Pending`. Balance availability against schedulability and node autoscaling.

## 24. Databases: Migrations, Pools, and Ownership

Not every service needs a database. If it does, the template should provide a module/pattern covering:

- Schema owned by the service.
- Appropriate migration tool like Flyway/Liquibase or org-standard mechanism.
- Versioned, reviewable, and controlled migrations.
- Connection pool with min/max/timeouts sized to database capacity.
- Transaction boundaries at the use-case layer.
- Database retries per semantics, never blindly retrying entire transactions.
- Clear backup/restore and disaster recovery ownership across service/platform.
- Least-privilege data access.
- DB telemetry: pool wait, active connections, query latency, locks.
- Tests using a production-compatible DB engine, not only in-memory fakes for all cases.

### 24.1. Expand-and-Contract Migrations

During rolling/canary deployments, old and new versions run side by side. A backward-incompatible schema change causes errors or makes rollback impossible.

Common workflow:

1. Expand: add columns/tables/constraints compatible with both v1 and v2.
2. Deploy code that reads/writes adaptively for the transition period.
3. Backfill data in a controlled manner with reconciliation.
4. Shift traffic/feature flags.
5. Verify no consumers still depend on the old schema.
6. Contract: remove legacy parts in a separate change.

Templates should provide checklists and migration tests rather than defaulting to "app startup runs `ALTER TABLE` in production" for every organization.

### 24.2. Connection Pools Do Not Scale Infinitely

For example, 20 Pods each with a max pool of 40 connections can open 800 DB connections. If the database handles 300 connections, autoscaling the service can saturate it. Max pool per Pod must be chosen alongside `maxReplicas` and database capacity.

## 25. Messaging Profile: Event Contracts and At-Least-Once Processing

A consumer skeleton needs to differ from an HTTP controller.

Important defaults:

- Event envelope containing `eventId`, `eventType`, version, `occurredAt`, and correlation context.
- Consumer group/partition key per domain.
- Schema versioning/compatibility and contract tests.
- Bounded concurrency and processing timeouts.
- Ack/offset commits only per semantics after successful processing.
- Bounded retries, backoff/jitter, and DLQ/quarantine.
- Idempotency on broker redelivery.
- Poison message handling and replay capability.
- Metrics for processing rate, lag, queue age, retries/DLQ.
- Graceful shutdown and checkpointing for long tasks.
- PII/retention controls on event payloads.

Example event envelope:

~~~json
{
  "eventId": "d6d6-example-id",
  "eventType": "CatalogItemPublished",
  "eventVersion": 1,
  "aggregateId": "item-90021",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-12T07:20:00Z",
  "traceContext": "example-propagated-context",
  "payload": {
    "itemId": "item-90021",
    "category": "BOOKS"
  }
}
~~~

This is an illustrative schema. Never assume a broker guarantees end-to-end exactly-once delivery, even if it supports broker-scoped transactions. External side effects and database sinks still require idempotency or coordinated processing.

### 25.1. Transactional Outbox

If a use case commits database state and publishes an event, avoid non-atomic dual writes. Templates can offer an outbox module/pattern, but do not force every service to have an outbox table if it publishes no domain events.

When an outbox relay replays after a crash, consumers can receive duplicate events; `event_id` and deduplication remain essential.

## 26. Default CI/CD: From Source to Evidenced Artifacts

A standard pipeline can include:

~~~text
Pull request
    |
    +--> Lint / format / static analysis
    +--> Unit tests
    +--> Contract / integration tests
    +--> Dependency vulnerability / secret scan
    +--> API schema compatibility checks
    |
    v
Merge to protected branch
    |
    v
Build artifact + immutable image digest
    |
    +--> SBOM / provenance / signing policy
    +--> Container scan
    |
    v
Deploy staging
    |
    +--> Smoke / migration / basic resilience checks
    |
    v
Production rollout (rolling/canary/blue-green)
    |
    +--> Deployment markers
    +--> Readiness and SLO guardrails
    +--> Pause/rollback on failure
    |
    v
Post-deploy observation + catalog update
~~~

A good pipeline is **a controlled release path**, not just building a JAR and pushing an image.

Key settings:

- Protected branches and code reviews.
- Least-privilege CI identities; avoid long-lived secrets when identity federation is available.
- Locked or version-governed dependencies.
- Build artifacts traceable to commit/run.
- Never use mutable image tags as rollback evidence.
- Scanner outputs with clear severity handling and false-positive policies.
- Secrets never printed to logs.
- Never run untrusted code with access to production secrets.
- Deployments require appropriate environment, approvers, and audit trail per risk tier.
- Rollback targets and runbooks immediately discoverable during incidents.

Never assume a green CI run means the service works under production traffic and data. Combine it with observability, progressive rollouts, and business correctness checks.

## 27. Testing Pyramid and Mandatory Checks

| Test layer | Question answered |
|---|---|
| Unit tests | Are domain logic and validation correct? |
| Component tests | Is controller/application behavior correct? |
| Integration tests | Do DB/messaging/external adapters work? |
| Contract tests | Are APIs/events compatible between producer and consumer? |
| Security tests | Authn/authz, tenant isolation, input boundaries? |
| Migration tests | Do old/new schemas work together during rollout? |
| Smoke tests | Does the newly deployed artifact serve basic flows? |
| Load/performance tests | Do SLOs/throughput hold under representative load? |
| Resilience tests | When dependencies time out/429, does the service degrade properly? |
| Recovery tests | Do rollback, replay, and restore work? |

### 27.1. Unit Tests Don't Need a Full Cluster

Service templates should let domain/application tests run fast and independently. Tests needing a real DB or broker can use Testcontainers or standardized integration environments. Never test production SQL solely against an in-memory DB with different semantics and assume migrations and locks are verified.

### 27.2. Contract Tests Reduce Cross-Version Failures

In Microservices, each service deploys independently, so consumer v1 may call producer v2 and vice versa. Contract testing catches removed fields, semantic changes, or incompatible event schemas before rollout.

### 27.3. Testing Failure Modes as Part of Quality

An HTTP service must test that it does not hang indefinitely when an upstream stops responding. A queue consumer must test that redelivery does not create duplicate side effects. A database-backed service must test transactions/rollbacks and connection pool exhaustion appropriately.

Templates provide **test frameworks and helpers**, while specific failure modes must be written by teams based on their real dependencies.

## 28. IaC, Deployment, and Environment Governance

An important principle: dev, staging, and production configs must have clear relationships and documented differences.

Options include:

- Kustomize base + overlays.
- Helm charts with values/schema.
- Terraform/Pulumi or equivalent IaC for cloud resources.
- GitOps controllers to reconcile workloads.
- Policy-as-code for guardrails.
- External secret operators/workload identity.

A layout:

~~~text
deploy/
├── base/
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── hpa.yaml
│   └── kustomization.yaml
└── overlays/
    ├── dev/
    ├── staging/
    └── production/
~~~

Do not blindly apply identical `maxReplicas`/timeout/DB pool values across all three environments. Nor should each environment be configured untraceably. Every override needs a reason, an owner, and reviewability.

### 28.1. Promoting the Same Artifact

Ideally, the same immutable artifact is tested and promoted across environments; only environment configuration changes in a controlled way. Avoid rebuilding from source at the last minute when deploying to production and running a different binary from staging.

### 28.2. Versioning and Rollback

Deployment records should capture source SHA, build ID, image digest, config revision, deployment ID, region, and rollout stage. Rolling back an artifact does not necessarily roll back database migrations or written data; runbooks must state these limits.

### 28.3. Progressive Delivery

For critical services, templates can include default canary/rollout guardrails; however, traffic-shift rates and durations must be calibrated to SLOs, traffic volume, and risk tier.

For example, a 1% canary on a service receiving 20 requests/day lacks enough sample size to infer safety in 5 minutes. Conversely, a payment correctness bug may warrant an immediate halt even on very few requests.

## 29. Service Ownership and Catalog

Every service should have a minimum profile:

~~~yaml
apiVersion: platform.example.invalid/v1
kind: ServiceMetadata
metadata:
  name: catalog-service
spec:
  domain: product-catalog
  owner: catalog-team
  lifecycle: production
  runtimeProfile: java-http
  operationalTier: tier-2
  repository: org/catalog-service
  runbook: docs/runbook.md
  apiContract: api/openapi.yaml
  sloDocument: docs/slos.md
  dataClassification: internal
~~~

This is an **illustrative metadata schema**, not a built-in Kubernetes CustomResource. Platforms may use Backstage catalog or a custom system; translate fields/schemas to match the chosen tool.

The profile should specify:

- Who is accountable when the service fails.
- What business capability the service supports.
- Where the repository, dashboards, traces, and alert rules live.
- API/event contracts and dependencies.
- Runbook and rollback strategy.
- SLOs, tier, and on-call rotation.
- Data owner and information classification.
- Deployment environments.
- Last ownership review timestamp.

Never leave an individual who has left the organization as owner without a successor team. Ownership must be periodically reviewed and updated during reorganizations.

## 30. Runbooks Created from Day One

A default runbook should not be an empty file containing only "TODO". It can provide a structure with steps and links to fill in before production:

~~~markdown
# Catalog Service Runbook

## Overview
- Service owner:
- Operational tier:
- Source repo:
- Production dashboard:
- Tracing search:
- Log search:
- Deployment history:
- SLO:

## Common alerts
- High error rate:
- High latency:
- Dependency timeout:
- Pod not ready:
- DB pool exhaustion:

## Triage
1. Confirm user/business impact.
2. Check recent deployments/configs/flags.
3. Compare traffic, errors, latency, and saturation by version.
4. Open representative failing/slow traces.
5. Check dependencies.

## Mitigation
- Pause rollout:
- Shift canary traffic:
- Turn feature flag off:
- Scale capacity safely:
- Apply fallback only when approved:

## Recovery
- Rollback target:
- Data compatibility caveats:
- Queue/in-flight work:
- Verify business SLI:
- Escalation contacts:
~~~

Do not embed internal worker status inside a service README itself; this is a lesson example of a runbook structure. Real commands require permission and environment verification; never place unapproved production data-deletion commands into auto-runnable runbooks.

### 30.1. Operational Readiness Review

Before production, the team should know who receives alerts, be able to roll back, and have at least one dashboard answering "are users succeeding?".

## 31. Template Versioning and Upgrades

Many organizations miss this: creating new services is fast, yet two years later dozens of services diverge because templates were copied at different points in time.

Distinguish:

- **Template version:** version of the skeleton and generator.
- **Starter/library version:** version of shared code updated as a dependency.
- **Runtime version:** JDK/Spring Boot/container base.
- **Platform API version:** contracts for CI, deploy manifests, telemetry, secret managers.
- **Service release version:** version of the specific business service.

A new template release does not automatically update previously generated repositories.

### 31.1. Upgrade Strategy

1. Keep shared code in semantically versioned libraries/starters with changelogs.
2. Use controlled dependency update automation paired with test matrices.
3. Write upgrade guides for breaking changes.
4. Provide codemods/migration scripts for repo structure changes, executed under review.
5. Track which services run outdated versions and their associated risks.
6. Maintain clear compatibility windows without forcing overnight upgrades across all services.
7. For critical security patches, establish a fast rollout and verification process.
8. Deprecate old template profiles with advance notice and migration paths.

### 31.2. Testing the Template Itself

A service generator must test:

- Generating repos with various valid names/hyphens.
- No unreplaced placeholders left in generated artifacts.
- Working with multi-level package names.
- Clean build/tests on CI.
- Running locally with the supported dev profile.
- Container starting as non-root.
- Probes returning expected results.
- Metrics/traces/logs exporting to a test collector.
- Deploying to staging via the sample pipeline.
- No hardcoded secrets or overly broad permissions.
- Every opt-in profile has smoke tests.

A template is **a platform team product**, requiring versioning, release notes, tests, and support just like a production library.

## 32. Governance: Policy-as-Code and Time-Bound Exceptions

Effective governance must answer "what is mandatory, where is it checked, and who can approve exceptions?".

Example policies:

| Rule | Enforcement point | Evidence |
|---|---|---|
| No committed secrets | PR pipeline | Secret scan report |
| Non-root container image | Build/deploy policy | Security context scan |
| Artifact provenance | Release pipeline | Build attestation |
| Service has owner | Catalog validation | Valid metadata |
| Health probes defined | Manifest validation | Runtime smoke test |
| Resource requests set | Admission/manifest lint | Deployment configuration |
| CI tests present | Branch protection/pipeline | Test results |
| SLO and runbook for high tiers | Readiness review | Links and reviewer |
| No public admin endpoints | Network/security policy | Route validation |
| No banned dependencies | Dependency policy | Audit report |

Do not turn policies into a set of "checkboxes" disconnected from risk. For instance, requiring an HPA on a 10-minute nightly cronjob makes little sense.

### 32.1. Exception Management

A good exception includes:

- Service, policy, and technical justification.
- Risk assessment and impact.
- Temporary compensating controls.
- Owner and properly authorized approver.
- Expiration date and review date.
- Plan to return to the golden path.

Never use an unrestricted `SKIP_SECURITY_CHECKS=true` environment variable across repositories to "simplify things". Exceptions must be explicit, time-bound, and audited.

### 32.2. Product Team Autonomy Boundaries

The platform team owns shared mechanisms and guardrails. Service teams own business logic, SLOs, and choices within permitted bounds. Never require the platform team to write every small change for product teams, as that undermines self-service.

## 33. Developer Experience: Local Run and New Service Creation

An ideal self-service flow:

~~~text
Developer opens service generator / internal developer portal
       |
       v
Select profile: java-http
       |
       v
Enter service name, domain, owner, environment
       |
       v
Generator creates repository from specific template version
       |
       v
CI builds/tests and checks policies
       |
       v
Run locally with test dependencies
       |
       v
Deploy to staging sandbox
       |
       v
Receive links to API docs, dashboard, traces, logs
       |
       v
Service readiness review and production rollout
~~~

Experiences to provide:

- Short, accurate, runnable getting-started guide.
- Stable single command for build/test/local run.
- No production credentials required for local development.
- Safely scoped dev secrets or local mocks.
- Sample data free of real customer information.
- Generator errors with clear messages and remediation steps.
- Guidance for adding dependency profiles without breaking shared configs.
- Support, feedback, and template improvement channels.

Time-to-first-deploy can be a useful KPI, but must measure from service initialization until the service genuinely serves and emits telemetry in staging—not merely when the repository is created.

## 34. Creating Services Easily Does Not Mean Every Feature Should Be a Microservice

An overly convenient platform can cause "microservice sprawl": spawning a separate service for every tiny feature without clean domain boundaries, inflating network, deployment, data, and on-call overhead.

Before using a template, ask:

- Is this an independent bounded context or a module of an existing service?
- Is there a genuine need for independent release, scaling, or ownership?
- Which service owns the data, and are there complex cross-entity transactions?
- Is the API between the two modules stable?
- Will adding a service significantly increase the call graph and latency?
- Can the team operate it 24/7 and handle incidents?
- Could the goal be achieved with a modular monolith or library?

**Templates standardize how services are created and operated; they do not replace the architectural decision of whether to split a service.**

## 35. Metrics for Evaluating Service Templates

A platform program should measure outcomes instead of merely counting generated repositories.

| Metric | What to learn |
|---|---|
| Time to first successful staging deploy | How long does a new service take to run and emit telemetry? |
| Golden path adoption | How many services use supported profiles? |
| Upgrade lag | How many services lag behind on runtime/starter security updates? |
| Security guardrail coverage | Percentage of services with policies and valid evidence? |
| Observability coverage | How many services emit standard traces/metrics/logs? |
| Operational readiness | Do relevant tiers have owners, SLOs, runbooks, on-call? |
| Incident recurrence | Are repeated misconfiguration incidents decreasing? |
| Deployment rollback success | Can services recover when a new release fails? |
| Developer satisfaction | Is the template easy to use; where are error messages confusing? |
| Maintenance cost | How much platform effort goes into supporting/fixing drift? |
| Production SLO | Actual reliability of services using the template |
| Exception aging | Which exceptions are overdue or unreviewed? |

Account for workload quality and complexity when comparing. A high-tier service with payment integrations may require more test stages than a simple internal service; a longer time-to-deploy does not automatically reflect a poor template.

## 36. Common Anti-Patterns

1. **Copying an old repo as a template:** brings along secrets, outdated configs, and unused dependencies.
2. **Hello-World-only templates:** lack deployment, observability, and ownership.
3. **Forcing every service onto one database/broker:** unnecessary coupling and operational overhead.
4. **Hardcoding production defaults in source:** makes environment switching hard and risky.
5. **Exposing actuator/admin endpoints publicly:** expands attack surface.
6. **Omitting HTTP client timeouts:** thread/pool exhaustion when dependencies fail.
7. **Infinite retries or retrying all errors:** amplifies outages.
8. **HTTP error metrics only:** misses business correctness and queue completion.
9. **Liveness without readiness:** receives traffic too early during Pod startup.
10. **Readiness depending on all external systems:** one shared outage removes every Pod from routing.
11. **Containers running as root by default:** violates least privilege unnecessarily.
12. **Missing resource requests:** undermines scheduling and HPA.
13. **Each service inventing log fields and trace protocols:** fragments observability.
14. **No migration compatibility:** rolling updates break older versions.
15. **Returning HTTP 200 for all errors:** breaks alerting and client semantics.
16. **Templates generating non-idempotent Kafka consumers:** redeliveries cause duplicate side effects.
17. **No immutable rollback target:** unclear which image to revert to.
18. **Missing ownership and runbooks:** services are orphaned during incidents.
19. **Copy-pasting shared code instead of versioned libraries:** bug fixes require manual edits across dozens of repos.
20. **Templates with no migration path:** new repos stay clean while older repos rot.
21. **Policies running only in optional pipelines:** guardrails are easily skipped.
22. **Overly rigid policies:** teams invent workarounds instead of following the golden path.
23. **Untested generators:** newly generated services fail to build or retain unreplaced placeholders.
24. **Measuring templates by service count:** encourages pointless fragmentation.
25. **Missing data classification:** logs/warehouses copy PII uncontrollably.

## 37. Practice Exercises

### Exercise 1 — Choosing Defaults by Workload

Service A is a CPU-heavy REST API, Service B is an 8-partition Kafka worker, and Service C is a nightly cron job. Should all three default to 65% CPU HPA, `maxReplicas: 20`, and public Service/Ingress?

**Answer:** No. API A may use CPU HPA if benchmarks validate it; Kafka B should watch consumer lag, partition count, throughput, idempotency, and DLQ; cron C typically uses a Job/CronJob with concurrency/deadline/checkpoint and needs no public ingress. Templates should offer distinct profiles.

### Exercise 2 — Timeouts

The Gateway has a 1.5s deadline. Checkout sequentially calls Inventory (300 ms), Payment (1,000 ms), Order DB (200 ms), plus 250 ms local processing.

The minimum sum is roughly 1,750 ms, exceeding the 1,500 ms deadline. Redesign by parallelizing independent steps, caching appropriately, justifying an SLO increase, or switching to an async workflow. Never "fix" it by giving every dependency a 5-second timeout.

### Exercise 3 — Retries and Idempotency

A payment `POST` can cause side effects. The client times out before receiving a response, yet the server may have committed. Should the template retry automatically?

**Answer:** Only when the contract supports safe idempotency/retries. Preserve the same idempotency key, respect the overall deadline, and resolve uncertain states via status lookup/reconciliation.

### Exercise 4 — Config Drift

Staging uses a sandbox provider while production uses the live provider. A developer commits the sandbox endpoint into `application.yaml` as a default and production fails to override it.

**Question:** How should the template prevent this error?

**Hint:** Separate externalized config per environment, validate required properties at startup, prohibit dangerous fallbacks in production, test manifests and config policies in CI, and use config revisions/audits.

### Exercise 5 — Non-Root Containers

The template runs non-root, yet the framework needs to write temp files to `/tmp` while the Pod enables `readOnlyRootFilesystem`.

**Question:** What is the proper fix?

**Hint:** Mount a writable `emptyDir` for the controlled temp path with appropriate permissions rather than disabling the entire security context just to make the app start. Monitor disk usage and cleanup.

### Exercise 6 — Ownership

A new service deploys without a runbook, owner, or dashboard; three months later it fails and nobody knows who to contact.

**Question:** Which guardrails belong in the golden path?

**Hint:** Mandatory service catalog metadata/owner, telemetry links, runbook skeleton, and operational readiness checks before production—not just checking CI builds.

### Exercise 7 — Template Version Drift

The platform fixed a security bug in the starter. 30 services still use older starter versions.

**Question:** Is updating the template generator sufficient?

**Answer:** No. The generator only affects new repos; you need dependency upgrade paths, automated PRs, compatibility tests, adoption tracking, and prioritized patching workflows.

### Exercise 8 — API Correctness

A service returns HTTP 200 with a body containing `message="error"` when the database times out.

**Question:** What are the consequences?

**Hint:** Clients may treat the request as successful; HTTP-status-based metrics/alerts miss the outage; retries/circuit breakers and SLOs miscalculate. Use status/error semantics aligned with domain outcomes.

### Exercise 9 — Exception Management

A legacy service cannot immediately run non-root because an old library writes to a root-only directory.

**Question:** Should the policy be dropped organization-wide?

**Answer:** No. Create an exception with an owner, justification, risk assessment, expiration date, compensating controls, and remediation plan, while keeping non-root defaults for everything else.

### Exercise 10 — Service vs. Module

A team wants to split a small formatter class into its own microservice because the generator creates a repo in minutes. What should they consider?

**Hint:** Bounded context, ownership, scaling, call overhead, latency, reliability, and deploy/on-call/data boundaries. Keeping it as a module or library avoids creating a new failure domain.

## 38. Pre-Release Service Template Checklist

### Structure and Contracts

- [ ] Generator creates a repository from valid name/domain/owner metadata.
- [ ] Standard build system with no unreplaced placeholders.
- [ ] Clean build; unit/integration tests pass.
- [ ] API/event contracts versioned with compatibility rules.
- [ ] Validation, error mapping, and pagination/input limits present.
- [ ] Idempotency mechanism/pattern included for side-effecting operations.
- [ ] No unrelated dependencies forced onto profiles that don't need them.

### Runtime and Security

- [ ] Externalized configuration failing fast on required settings.
- [ ] No hardcoded secrets or production credential fallbacks.
- [ ] Identity/authentication/authorization per policy.
- [ ] Outbound clients have timeouts, bounded retries, and telemetry.
- [ ] Non-root container with least privilege.
- [ ] Traceable image artifact with vulnerability scanning.
- [ ] Management endpoints not inadvertently public.
- [ ] Appropriate resource requests, lifecycle/shutdown, and probes.

### Observability and Operations

- [ ] Structured logs free of tokens/sensitive PII.
- [ ] Metrics by route and dependency with a cardinality policy.
- [ ] Tracing across HTTP/async boundaries with service metadata.
- [ ] SLO/runbook/owner/catalog links populated before production.
- [ ] Deployment markers and discoverable rollback targets.
- [ ] HPA/queue profile tuned to actual load, not blindly copied targets.
- [ ] Graceful shutdown does not drop requests/jobs.
- [ ] Smoke tests and key resilience failure-mode tests present.

### Delivery and Governance

- [ ] PR checks, branch protection, and release pipelines tested.
- [ ] Artifacts promoted with clear provenance/digests.
- [ ] Staging deployment works and emits telemetry.
- [ ] Production rollouts include tier-based guardrails/approvals.
- [ ] Manifests/IaC and policy checks have owners.
- [ ] Upgrade paths for templates/starters and changelogs exist.
- [ ] Approved, time-bound exceptions where needed.
- [ ] Designated recipients for template feedback and support.

## 39. Suggested Adoption Roadmap

### Phase 1 — Pick a Narrow Golden Path

Start with the most common Java/Spring Boot HTTP profile. Interview several teams, collect past misconfigurations/incidents, and select high-value guardrails. Avoid building a "universal microservice framework" upfront.

### Phase 2 — Build a Reference Service and Test Like a Product

The generator must produce a service that builds, runs locally, and deploys to staging with request validation, telemetry, probes, non-root image, and accurate README. Test the template across all repo generation paths.

### Phase 3 — Pilot with Real Services

Have one or two teams create new services, recording time-to-first-deploy, errors encountered, steps requiring help, and where escape hatches were desired. Refine the template from evidence-based feedback.

### Phase 4 — Extract Reusable Libraries from the Scaffold

Move retry/logging/telemetry/security helpers into versioned starters or platform capabilities. Avoid copying the same 1,000 lines into every repo when updates can ship via dependency versions.

### Phase 5 — Selectively Expand Profiles

Add queue-worker, scheduler, and batch profiles when demand recurs sufficiently. Each profile gets tests, docs, dashboards, and an owner.

### Phase 6 — Govern Upgrades and Drift

Set minimum supported versions, dependency automation, security patch rollouts, and a service catalog. Track services on older defaults and support upgrades by risk level.

### Phase 7 — Measure Impact

Track time-to-production, incident patterns, adoption, upgrade lag, platform support burden, security compliance, and developer feedback. Remove annoying configs that don't reduce risk, and add guardrails backed by incident evidence.

## 40. Takeaways

A **service template** is not merely a bundle of files to spin up a first endpoint. It is the starting point of a Microservice's operational contract: identity, APIs, data ownership, configuration, secrets, security, observability, resource planning, deployment, rollback, tests, and support responsibilities.

Some defaults should be mandatory—such as non-root containers, no hardcoded secrets, tracing correlation, validated config, artifact provenance, and ownership. Other parameters must be workload-driven, such as CPU/memory requests, HPA targets, connection pool sizes, retry budgets, and SLOs. Still other components should be strictly opt-in when genuinely needed, such as Kafka, caches, schedulers, or databases.

A good golden path reduces repetitive work without hiding essential complexity, upgrades cleanly via versioning, tests the template itself, and provides an accountable exception mechanism. It empowers teams with **autonomy in business logic while adhering to valuable safety and operational standards**.

**Core principle: standardize the repetitive parts and risk boundaries, not blindly every architectural decision. Every new service should start with reliable security, observability, deployment, and ownership—then be tuned to real workloads and SLOs.**
