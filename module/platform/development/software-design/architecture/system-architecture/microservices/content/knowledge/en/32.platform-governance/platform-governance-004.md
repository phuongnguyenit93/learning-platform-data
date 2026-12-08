# Shared Standards for Identity, Observability, and Contracts

> **Topic:** Software Design · System Architecture · Microservices  
> **Knowledge Area:** Platform and Governance  
> **Objective:** Design a set of platform standards for **identity**, **observability**, and **integration contracts** so multiple service teams can deploy independently while remaining secure, operable, compatibility-verified, and consistently coordinated.

## 1. Why Are Shared Standards Needed in a Microservices Architecture?

Suppose an organization has Order, Payment, Inventory, Customer, Notification, and Reporting services. Each team chooses its own language, framework, database, and release cadence. That independence is a strength of microservices, yet without minimal standards, integration and operational costs escalate quickly:

- Order Service uses one JWT verification approach, Inventory accepts a custom API key, and Payment trusts a client-supplied header.
- Each service uses a different name for the same concept of user, tenant, transaction, and correlation.
- When checkout fails, logs across three services lack a shared **trace_id**; operators cannot tell which layer broke.
- Order publishes **amount** in VND, Payment interprets it as minor units, and Reporting changes its calculation without notifying consumers.
- Public APIs change fields without compatibility checks against older mobile apps.
- One team puts email or `orderId` into metric labels, causing cardinality explosion, overloading the observability backend, and driving up storage costs.
- Ownership is unclear when an event schema breaks consumers or data goes missing between two services.

A set of platform standards addresses the **cross-cutting interfaces** shared across services. It is not meant to force every team onto one domain model, one database, one monolithic utility library, or one single framework.

**Three pillars:**

1. **Identity:** Which user or workload is making the request? How is access verified and propagated across trust boundaries?
2. **Observability:** Can we reconstruct a request path, understand system health, and measure SLOs without leaking data or blowing up costs?
3. **Contracts:** How do producers and consumers agree on schemas, semantics, errors, versioning, latency, idempotency, and compatible evolution?

These pillars must be backed by **lightweight governance, automated checks, ownership, executable documentation, and golden paths** so standards become the easiest default—not a rarely read PDF.

## 2. Standardization vs. Centralization

**Standardization:** Multiple independent teams follow the same essential rules at boundaries. For instance, every service has a clear service identity, emits standard trace context, and publishes versioned OpenAPI specs.

**Centralization:** One team or system controls every decision and execution step. Over-centralization becomes a bottleneck: every service waits on the platform team to add an endpoint, cut a release, or patch a shared library.

A sound target is **centralize platform capabilities, decentralize domain decisions**:

~~~text
Platform team
  ├── Identity/PKI/secret primitives
  ├── OpenTelemetry collection, schemas, dashboard templates
  ├── API/event contract registries + CI checks
  ├── Starter projects / policy-as-code / golden paths
  └── SLO, security and incident governance

Domain teams
  ├── Own their API/event semantics and data
  ├── Choose safe implementations within guardrails
  ├── Maintain service SLOs and incident runbooks
  ├── Verify consumers and backward compatibility
  └── Operate services and fix domain defects
~~~

A standard is valuable when it clearly states **what is mandatory**, **what is recommended**, **what is optional**, **how it is verified**, and **how to request an exception**. Saying "teams should practice good security" is not verifiable.

## 3. Map of Platform Standards

| Layer | Standard question to answer | Tangible output |
|---|---|---|
| **User identity** | Who logged in, who issued the token, which audience is valid? | OIDC/OAuth profile, issuer config |
| **Workload identity** | How does Service A prove it is Service A? | Workload ID, mTLS/short-lived credentials |
| **Authorization** | What action can this principal perform on which resource? | Policies, scopes, role/attribute rules |
| **Trace context** | Which services did the request traverse? | W3C Trace Context, trace/span IDs |
| **Logs** | Are errors described consistently and searchably? | JSON log schema, redaction policy |
| **Metrics** | Are health, SLOs, and saturation measurable? | Metric conventions, label budgets |
| **API contracts** | Do client/server agree on paths, types, errors, auth, behavior? | OpenAPI, examples, compatibility reports |
| **Event contracts** | Do producers/consumers understand payloads and delivery semantics? | AsyncAPI/schema registry, version policies |
| **Data contracts** | Do projections share meanings, freshness, and ownership? | Dataset contracts, DQ rules |
| **Governance** | Who owns, checks, and approves exceptions? | Service catalog, CI gates, ADRs/runbooks |

Not every technology in the table is required on day one. A small organization may start with OIDC/JWT, structured logging, tracing, and OpenAPI; an org with many services may need workload identity, a schema registry, policy-as-code, and a contract broker.

## 4. Design Principles for Shared Standards

1. **Explicit trust boundaries:** Never trust requests inside a cluster merely because they come from an internal IP address.
2. **Least privilege:** Grant users/workloads only the permissions needed, for the duration needed.
3. **Explicit contracts:** Never rely on "two services' code implicitly understanding each other" instead of a contract.
4. **Stable identity:** Service names, contract identifiers, and semantic attributes must follow consistent rules.
5. **End-to-end context:** Trace IDs, error codes, and request deadlines must not be dropped across proxies, queues, or batches.
6. **Fail safe:** When unable to verify a token, contract, or essential telemetry source, handle per risk policy rather than defaulting to PASS.
7. **Data minimization:** Logs/traces/tokens carry only necessary fields, with access control and retention.
8. **Backward compatibility by design:** Producer and consumer versions can coexist during rolling deployments.
9. **Automation first:** Verify schemas, policies, static rules, and instrumentation in CI or admission control.
10. **Clear ownership:** Platform owns primitives; domain teams own service semantics and SLOs.
11. **Measured usefulness:** Standards must cut incidents, lead time, or cost—not just add checklists.
12. **Versioned evolution:** Standards and tooling upgrade with roadmaps, migrations, and time-bound exceptions.

**Do not standardize everything.** Table names, domain algorithms, or internal code organization can vary as long as boundary behavior and platform guarantees hold.

## 5. What Kinds of Identity Exist?

Multiple identities can coexist in a single request:

- **Human user:** End user logged into the application.
- **Client application:** Registered web/mobile app or batch client.
- **Workload/service:** Running Order Service or Payment Worker.
- **Tenant/organization:** Business boundary of data and access rights.
- **Operator/administrator:** Privileged operator.
- **Automation:** CI/CD pipeline, scheduled job, or integration agent.

Example:

~~~text
User Alice
   |
   | logs in via OIDC
   v
Web/Mobile Client
   |
   | access token scoped to Order API
   v
Gateway → Order Service
           |
           | calls Payment Service with Order's workload identity
           | plus authorized user context per policy
           v
        Payment Service
~~~

Do not conflate **user identity** with **workload identity**. Payment can verify the call came from Order Service, yet still needs to check whether the action is allowed under the user's permissions and business state.

**Services communicating securely does not mean they automatically have permission to read every user's data.**

## 6. OAuth 2.0 and OpenID Connect: Distinct Roles

**OAuth 2.0** is a framework for delegating access to resources via access tokens and appropriate flows.

**OpenID Connect (OIDC)** adds a user authentication layer atop OAuth 2.0, where the **ID token** conveys user authentication details to the OIDC client per contract.

Key rules:

- APIs accept an **access token** intended for that API; **never use an ID token as an access token** just because both are JWTs.
- Do not assume every access token is a JWT; tokens can be opaque and require introspection via an appropriate mechanism.
- Tokens must verify **issuer, audience, signature, expiration, algorithm, and claims per policy**.
- Avoid accepting JWTs from an arbitrary client-supplied issuer; issuer/trust configurations must be managed.
- Public web/mobile clients use flows suited to client traits; **Authorization Code + PKCE** is typically chosen for suitable clients, without storing client secrets in mobile code.
- For service-to-service calls, use workload identity, mTLS, client credentials, or token exchange depending on the threat model.
- Authorization cannot rely solely on `authenticated=true`.

### 6.1. Why Is Audience Needed?

A token issued for **Inventory API** must not be accepted by Payment API merely because the signature from the same Identity Provider is valid. The audience (`aud`) identifies the intended target resource. Skipping audience checks enables **token confusion** and breaks service boundaries.

Similarly, a token with scope `orders.read` does not grant `payments.refund`.

## 7. Token Verification Standard for APIs

A reference profile for a resource server:

1. **Trusted issuer(s)** pre-configured.
2. **Audience** matches the target service/API.
3. **Signature** verified using keys/metadata from a trusted source, with caching and rotation policies.
4. **Temporal claims** including **exp**, **nbf**, and **iat** checked per policy; allow only small, controlled clock skew.
5. **Algorithm allowlist**; never trust a self-declared algorithm outside policy.
6. **Scopes/permissions** verified per endpoint/operation.
7. **Tenant/subject** interpreted with clear namespaces and ownership.
8. **Revocation/short lifetimes** suited to the risk model; never assume JWTs can be instantly revoked without a supporting mechanism.
9. **Failure behavior** clearly defined when keys/identity provider are unreachable; avoid failing open.
10. **Audit** privileged actions without logging raw tokens.

Example Spring Boot application configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com/realms/shop
~~~

This is only the **issuer configuration step** for a compatible app environment, not a complete security policy. Add **audience validation**, endpoint authorization, clock-skew/algorithm policies if needed, and integration tests. Exact config APIs depend on the Spring Security version in use.

Example HTTP-method permission setup:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
        .build();
}
~~~

**The function above is an illustrative example**, lacking complete CSRF/session policies, actuator/public endpoints, and object-level ownership validation. If the server uses browser cookies/sessions, handle CSRF at that boundary rather than disabling it just to make tests pass. Production code must include an audience validator and 401/403 tests.

## 8. Authentication, Authorization, and Object Ownership

**Authentication** answers "who is the principal?"  
**Authorization** answers "what can this principal do to this resource?"

For example, Alice holds a valid token with scope `orders.read`, yet Alice does not own **ORDER-BOB**. To prevent BOLA/IDOR:

~~~text
GET /api/orders/ORDER-BOB
Authorization: Bearer <valid access token for Alice>

Expected:
  Reject per resource ownership/tenant policy
  Never return Bob's order contents
~~~

Rules to consider:

- **Subject:** user ID, service principal, or delegated actor.
- **Action:** read, create, cancel, refund.
- **Resource:** specific order/payment/tenant/customer.
- **Context:** tenant, environment, risk, amount, MFA/step-up when needed.
- **Policy version:** applied rule version and audit trail.

RBAC uses roles/scopes for coarse-grained permissions; ABAC/ReBAC/domain checks may be needed for object-level permissions. The gateway can enforce coarse checks, but **the data-owning service must enforce required access checks at its own boundary**.

### 8.1. 401 vs. 403

- **401 Unauthorized:** request lacks valid credentials per the API's authentication scheme; may challenge for authentication.
- **403 Forbidden:** authenticated context is present, yet insufficient per policy.
- You may return 404 by design to avoid disclosing a resource's existence; stay consistent, and never skip logging/auditing because of it.

Responses must never leak raw tokens, internal group memberships, or sensitive policy details.

## 9. Workload Identity: Services Must Also Prove Who They Are

In Kubernetes, Deployment names, Pod IPs, and namespace labels organize resources, but **do not automatically provide cryptographic identity proof** for all network traffic.

Common mechanisms:

- **mTLS:** both sides verify certificate identities during connection setup.
- **SPIFFE-style IDs:** workload identities grounded in verified trust domains and workload selectors.
- **Short-lived service tokens:** issued to workloads based on established trust, avoiding long-lived secrets.
- **Cloud workload identity federation:** workloads prove identity via cloud/Kubernetes integration to obtain short-lived tokens.
- **Service mesh:** issues certificates, enforces mTLS, and applies identity-based policies within its deployment scope.

Example logical identities:

~~~text
spiffe://shop.example/ns/orders/sa/order-api
spiffe://shop.example/ns/payments/sa/payment-api
~~~

This is an **illustrative format**, not an assertion that these strings exist in any cluster. Trust domains, selectors, and policies must be verified by the identity provider.

**Never equate a Kubernetes ServiceAccount token with an access token accepted by every API.** Token audiences and trust policies must be configured on the receiving resource.

### 9.1. mTLS Does Not Replace Business Authorization

Order holding a valid certificate does not mean it can call **refund** for every customer. Payment must check operation, tenant, delegated authority, and business state.

mTLS authenticates a workload connection per trust configuration; business authorization governs access to specific resources.

## 10. Propagating Identity Across Layers Without Losing Trust Boundaries

A request might travel:

~~~text
User → Gateway → Order → Payment → External Provider
              |
              +--> Kafka Event → Reporting Consumer
~~~

Risks:

- Gateway accepts a client-set **X-User-Id** and downstream services trust it as verified identity.
- Order forwards the raw user access token to every service, even though the token's audience is only Order.
- Payment does not know which workload sent the request.
- A Kafka consumer reads an unprotected **requestedBy** field and treats it as admin authority.
- Trace baggage accidentally carries emails or JWTs across services.

Solutions:

1. Gateway verifies credentials and enforces its own policy; **never implicitly trust headers from the Internet**.
2. Each receiving service verifies tokens or trusted, integrity-protected identity assertions per architecture.
3. For **on-behalf-of/delegation**, use token exchange or a proper delegation mechanism with specific audience, scope, and expiry; never invent unverified "user headers".
4. Distinguish **initiating user** from **calling service** in audit logs.
5. Treat message metadata as untrusted unless integrity/origin is protected per policy.
6. Keep secrets/PII out of trace propagation headers.
7. Log principal/tenant identifiers in audit trails per security policy and cardinality budgets.

A single request can be both authenticated by **Order Service workload identity** and carry context that **Alice initiated checkout**; Payment still decides which permissions are actually delegated.

## 11. Multi-Tenancy Is a Security Boundary, Not Just a Label

In multi-tenant enterprise systems:

- Data may include `tenant_id` in primary/unique keys.
- Access tokens may carry tenant context, which must be checked against resource ownership.
- A user may hold roles across multiple tenants; never select the active tenant from an unverified header.
- Enforce tenant isolation in queries, cache keys, blob paths, event partitioning, or policy DBs per the chosen model.
- Audit records must state actor, tenant scope, resource, and action.
- Metrics can group by **tenant tier** instead of `tenant_id` when tenant counts are high.

Bug example:

~~~sql
-- DANGEROUS if order_id is only unique per tenant.
SELECT *
FROM orders
WHERE order_id = :order_id;

-- Safer when design requires tenant-scoped keys.
SELECT *
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND order_id = :order_id;
~~~

`authorized_tenant_id` must be established via access control policy, never copied blindly from a query parameter.

## 12. Secret Management and Credential Lifecycle Standards

An API can standardize OAuth and still leak secrets if pipelines and runtimes manage them poorly.

Platform requirements typically include:

- Never commit passwords, API keys, private keys, or tokens into repositories.
- Use a secret manager/KMS/HSM or approved mechanism for managing secrets.
- Prefer **short-lived credentials** and workload federation where appropriate.
- Define rotation, revocation, auditing, and behavior upon credential expiry.
- Separate permissions for **reading secrets**, **modifying secrets**, and **managing policies**.
- Untrusted pull-request CI jobs must never receive production deploy credentials.
- Logs, traces, crash dumps, and error responses must contain no secrets.
- Maintain emergency revoke/rotate capabilities when compromise is suspected.
- Distinguish encryption key management from signing key management and retention policies.

**Storing an encoded value in a Kubernetes Secret does not automatically make it secure.** Configure encryption at rest, RBAC, access logging, and environment-appropriate delivery paths; also protect the cluster control plane and backups containing Secrets.

## 13. Identity Standards Need a Verification Test Suite

Minimum test scenarios:

| Scenario | Expectation |
|---|---|
| Missing token | 401 or corresponding auth contract |
| Expired token | Rejected |
| Wrong token issuer | Rejected |
| Invalid token signature | Rejected |
| Valid token, wrong audience | Rejected |
| Insufficient token scope | 403 or equivalent policy |
| User A reads tenant B's data | Rejected without leaking data |
| Spoofed service token from another workload | Rejected |
| Key rotation in IdP | Old/new tokens handled properly during transition |
| Token revoked per app mechanism | Follows revocation policy |
| Delegated token exceeding original user permissions | Rejected |
| Identity provider temporarily unavailable | Clear failure behavior, no auto-bypass |
| Auditing for refund/admin actions | Minimal actor and business context logged, no tokens |

Test at API and trust boundaries, not just JWT-parsing utilities. Use identity provider test fixtures, safe JWKS mocks, and service-to-service communication tests; clearly separate simulated test setups from production configurations.

## 14. Observability: Three Signal Types and Linked Context

**Logs:** Detailed structured event records.  
**Metrics:** Quantitative time-series data measuring health, SLOs, and saturation.  
**Traces:** Execution paths and timings across a distributed request.

~~~text
               Single checkout request
                           |
                        Trace ID
                           |
        +------------------+------------------+
        |                  |                  |
      Gateway            Order              Payment
      span A             span B             span C
        |                  |                  |
        +------------------+------------------+
                           |
                           v
         Metrics: request count, duration, errors
         Logs: structured event with trace_id
         Traces: spans, attributes, parent/child context
                           |
                           v
               Alert, query, diagnosis
~~~

A sound observability system should answer:

1. Which requests failed and how many users were affected?
2. At which service/operation did the error occur?
3. Is it linked to a recent deployment, config change, or version?
4. Is a downstream dependency, database, queue, or external provider slow?
5. What is the impact on SLOs and business outcomes?
6. Who receives the alert and which runbook applies?

**Log files without correlation are just as hard to diagnose as a CPU-only dashboard.** Shared standards connect these signals together.

## 15. Standard Resource Identity in Telemetry

Every telemetry record should carry **resource attributes** identifying its source:

- **service.name:** Stable logical service name.
- **service.namespace:** Logical namespace, usable for grouping services/domains per conventions.
- **service.version:** Release version, image digest, or controlled version label.
- **deployment.environment.name** or the corresponding environment attribute per the semantic convention version in use.
- **cloud.region / k8s.namespace.name / k8s.pod.name:** When supported by infrastructure instrumentation and appropriate for data policies.
- **service.instance.id:** When distinguishing instances is needed, with bounded usage in metric labels.

Example attributes:

~~~text
service.name=order-api
service.namespace=shop
service.version=1.4.2
deployment.environment.name=production
k8s.namespace.name=shop-prod
cloud.region=example-region
~~~

These are **illustrative values**. OpenTelemetry semantic conventions evolve across versions; the platform should pick a version/compatibility policy and migration plan rather than letting teams rename attributes arbitrarily.

Distinguish **resource attributes** from **metric labels**: not every resource attribute should become a dimension on every metric. Pod/instance IDs can have high cardinality; collectors/backends need bounded policies.

## 16. W3C Trace Context: Preserving Traces Across HTTP

W3C Trace Context defines common headers like **traceparent** and **tracestate**. Before starting a new span for an HTTP request, server instrumentation can extract valid upstream context to link spans.

Illustrative `traceparent` structure:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Components include version, trace ID, parent/span ID, and trace flags. This header is a **format example**; validate per standard using standard instrumentation libraries rather than hand-rolled string splitting.

Flow:

~~~text
Gateway root/server span
   |
   | inject trace context into HTTP request
   v
Order server span
   |
   +--> DB client span
   |
   +--> Payment HTTP client span
                |
                v
          Payment server span
                |
                +--> Provider client span
~~~

Notes:

- A `traceparent` from the Internet is **caller-supplied context**, not proof of identity.
- Never use a trace ID as an authentication token.
- Never trust external baggage attributes like user role or admin flags just because they appear in baggage.
- Instrumentation may start a fresh trace if context is invalid or trust policies dictate it.
- Sampling flags guide trace sampling behavior; they do not guarantee all spans are always stored.

## 17. Async Tracing with Kafka, RabbitMQ, and Scheduled Tasks

Message-driven flows lack a continuous synchronous HTTP call chain. An event may be enqueued, retried, consumed by multiple consumers, or processed hours later.

~~~text
Order Service
  |
  | publish OrderConfirmed (event_id, trace context)
  v
Broker topic / queue
  |
  +--> Inventory Consumer
  |
  +--> Notification Consumer
  |
  +--> Reporting Consumer
~~~

Standardize:

- **event_id / message_id:** Event identifier for deduplication and auditing.
- **correlation_id:** Links related business operations per contract, never a secret.
- **trace context:** Context propagation per messaging instrumentation and trust policy.
- **causation_id:** Domain-dependent ID of the command/event causing the current event.
- **consumer group / operation:** Diagnostic attributes.
- **dead-letter/retry metadata:** Attempt counts and failure reasons in a standardized format.

Do not force every message consumption to be a direct child span of the original request if semantics involve long asynchronous delays or fan-out; **span links** can better express non-contiguous relationships.

Trace and event IDs serve **observability**; they do not replace business idempotency checks or message signing/authentication.

## 18. Structured Logging: A Shared Schema Beats Arbitrary Strings

JSON log example:

~~~json
{
  "timestamp": "2026-11-12T09:00:00Z",
  "severity": "ERROR",
  "service.name": "order-api",
  "service.version": "1.4.2",
  "environment": "production",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "event_name": "payment.authorization.failed",
  "error_code": "PAYMENT_PROVIDER_TIMEOUT",
  "operation": "authorize",
  "duration_ms": 1500,
  "retry_attempt": 1,
  "message": "Payment provider did not respond within deadline"
}
~~~

**Field names are an illustrative profile**; the platform team should map them to actual log semantic conventions/exporters, avoiding one service using `traceId` while another uses `trace_id` without mapping.

Fields to include:

- Timezone-aware/UTC timestamp with a clear timezone policy.
- Standardized severity and structured event name.
- Service/resource identity.
- Trace/span IDs when context is available.
- Stable error code and operation type.
- Duration, attempt count, and dependency where needed.
- Minimal business identifiers only when genuinely needed, governed by data classification policies.
- Never log tokens, passwords, card details, OTPs, or sensitive raw payloads.

**A log line is data, not a dumping ground for secrets just for debugging convenience.**

## 19. Log Level Rules and Avoiding Noise

| Level | Purpose | Examples |
|---|---|---|
| **DEBUG/TRACE** | Detailed diagnostics, level and scope controlled | Non-sensitive internal steps |
| **INFO** | Significant operational events, milestone completions | Major task start/completion |
| **WARN** | Recoverable anomalies, not yet failures | Controlled retry, slow data source |
| **ERROR** | Failed operations or violated critical invariants | Unknown charge outcome, failed transaction |

Do not log **INFO for every SQL query**, every heartbeat request, or every tiny object at high RPS; record counts and costs scale with traffic. Prefer metrics, sampled traces, and purposefully designed logs for HTTP counts and latency.

Do not log the same exception as ERROR five times across five layers if no new context is added. Log one primary error event at the accountable boundary while traces capture the full path.

## 20. Trace/Log Correlation in Java/Spring

A Spring Boot service can integrate OpenTelemetry instrumentation, Micrometer Tracing, or another platform-supported mechanism. Standardize:

- Instrumentation opens and closes spans with proper lifecycle management.
- HTTP clients auto-inject context via interceptors/instrumentation.
- Servers auto-extract context and create server spans.
- MDC/log encoders include `trace_id`/`span_id` per configuration.
- Context is preserved across thread switches, `CompletableFuture`, Reactor, executors, and messaging.
- Async tasks handle cancellation and avoid reusing expired contexts.
- Propagation uses trusted libraries, not a custom `X-Trace-Id` string assumed to be standard tracing.

Conceptual OpenTelemetry environment variables:

~~~text
OTEL_SERVICE_NAME=order-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=shop,service.version=1.4.2
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4317
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
~~~

Transport/protocol, TLS, authentication, and exporter support depend on the SDK/agent/version; port **4317** is commonly used for OTLP/gRPC in appropriate setups, though not guaranteed on every collector. In production, telemetry pipelines must have proper **network policies, credentials, TLS, and resource budgets**.

Never assume tracing works just because environment variables are set. Send a synthetic request and verify the span lands in the backend with accurate service and trace context.

## 21. Shared Metrics: RED, USE, and Business SLIs

### RED for Request-Serving Services

- **Rate:** Requests/s or operations/s.
- **Errors:** Error rate by meaningful classification.
- **Duration:** Response time, histograms, and percentiles computed in the observability backend.

### USE for Resources

- **Utilization:** Resource usage level.
- **Saturation:** Queue length, pending connections, thread/CPU throttling.
- **Errors:** Resource errors.

### Business SLIs

- Successful checkout ratio.
- Authorized/captured payments by business state.
- Absence of duplicate order processing.
- Time from `OrderConfirmed` to `InventoryReserved`.
- Percentage of events meeting freshness objectives.

Illustrative metric names:

~~~text
http_server_requests_total{service="order-api",route="/orders/{id}",method="GET",status_class="2xx"}
http_server_request_duration_seconds_bucket{service="order-api",route="/orders/{id}",le="0.5"}
payment_authorization_attempts_total{service="payment-api",outcome="timeout"}
kafka_consumer_lag{service="reporting-worker",topic="order-events",group="reporting"}
db_connection_pool_pending{service="order-api",pool="orders"}
~~~

These names are a **recommended profile**, not a claim that default SDKs/exporters emit them identically. The platform must choose a canonical naming/mapping convention so dashboards and alerts stay compatible.

**Metrics must reflect service boundaries**, and business-event metrics must be defined so retries/duplicate deliveries do not inflate counts.

## 22. Cardinality Budgets and Label Rules

Common mistake:

~~~text
http_requests_total{user_id="alice",order_id="O1",raw_path="/orders/O1"}
http_requests_total{user_id="bob",order_id="O2",raw_path="/orders/O2"}
...
~~~

Time-series counts multiply across users × orders × routes × statuses × pods, inflating costs and degrading queries.

Use bounded labels:

~~~text
http_requests_total{
  service="order-api",
  method="GET",
  route="/orders/{id}",
  status_class="2xx"
}
~~~

Rules:

1. Use **route templates**, never raw URLs/paths containing IDs.
2. Never put `request_id`, `trace_id`, `session_id`, email, phone, or `order_id` into metric labels.
3. If tenant breakdown is needed, consider **tenant tier** or bounded groups unless an explicit budget exists.
4. Set **per-metric series budgets** and suitable retention/storage tiers.
5. Monitor series counts, churn, label cardinality, ingestion failures, and backend costs.
6. Choose histogram buckets aligned with SLOs; too many buckets × labels also multiply series.
7. Consider aggregation/recording rules and log/trace sampling based on diagnostic needs.

**Metrics measure aggregate scale; traces and logs hold per-request detail within appropriate retention and access controls.**

## 23. Sampling, Retention, and Privacy in Observability

**Trace sampling** controls storage costs under high request volumes:

- **Head-based:** decides early when a trace starts; simple to implement, but can miss rare errors.
- **Tail-based:** inspects spans/trace data after a delay to retain error/slow traces; requires memory, routing/collector design, and explicit sampling rules.
- **Parent-based:** inherits the sampling decision from propagated context where appropriate.
- **Log sampling:** reduces repetitive log volume, with exceptions for security/audit records per policy.
- **Metrics:** generally need full completeness for key SLIs; never extrapolate total request counts directly from an uncalibrated trace sample.

Notes:

- Never infer production error rates from the error ratio of **error-biased tail-sampled traces**, because the sample is skewed.
- Audit/security logs carry distinct retention obligations; never sample them blindly.
- Trace exporters may need to scrub sensitive attributes before leaving a trust boundary.
- Separate retention across logs, metrics, and traces per legal/cost/SLO requirements.
- When collectors saturate or exporters drop spans, emit metrics on telemetry loss—never assume "no span = request didn't happen".

## 24. Alerting and SLOs: From Dashboards to Actionability

A pretty dashboard without an on-call owner or alert policy adds zero value during an outage.

Every service needs:

- **SLIs/SLOs** tied to user-facing behavior.
- **Error budgets** and burn-rate policies.
- Concise alerts on user-impacting symptoms, avoiding paging on every CPU spike.
- Incident severity, paging routes, and owners.
- Runbooks with steps to verify request paths, downstreams, rollouts, and rollbacks.
- Links from alerts to dashboards, traces, logs, and deployment history.
- Post-incident feedback loops to update instrumentation and contract tests.

Example SLOs:

~~~text
Order API availability:
  eligible requests successful / total eligible requests
  target: 99.9% in rolling 30 days

Order latency:
  fraction of eligible requests <= 500ms
  target: 99% in rolling 30 days
~~~

These are **examples**, not default SLOs. Define eligible requests, how 4xx responses count per policy, where timeouts are measured, and how planned maintenance is treated. Never count every HTTP 404 as a server failure; equally, never ignore a payment 503 just because a caller maps it to HTTP 200 with body `status: FAILED`.

## 25. Shared Error Taxonomy

Do not let every service invent arbitrary error shapes:

~~~json
{
  "type": "https://errors.example.com/payment/capacity",
  "title": "Payment temporarily unavailable",
  "status": 503,
  "code": "PAYMENT_CAPACITY_EXCEEDED",
  "detail": "Please retry later",
  "correlationId": "example-correlation-id"
}
~~~

A profile can follow **Problem Details for HTTP APIs** or an equivalent error envelope, chosen and published explicitly.

Principles:

- HTTP status expresses the HTTP-layer outcome class.
- Stable error **code** enables machine handling.
- Correlation/trace ID aids support/diagnostics without exposing sensitive data.
- Distinguish **validation**, **authentication**, **authorization**, **not found**, **conflict**, **rate limited**, **unavailable**, **timeout**, and **unknown outcome**.
- Never return stack traces, raw SQL, secrets, or internal topology names to clients.
- API clients must understand **retryability** and **idempotency** rather than blindly retrying all 5xx responses.
- Services may define domain-specific codes, but within the shared taxonomy and with clear ownership.

**Trace IDs do not replace business transaction IDs**, and HTTP statuses do not capture all business semantics.

## 26. HTTP API Contracts: More Than an OpenAPI Schema

A complete API contract covers:

1. **Method, path, and base URL/service discovery.**
2. **Request/response schemas**, required/optional fields, nullability.
3. **Authentication** and authorization scopes/audience.
4. **HTTP statuses** alongside error codes.
5. **Pagination, sorting, filtering**, and maximum payload sizes.
6. **Timeout, retry, and idempotency semantics.**
7. **Units, timezones, enum meanings**, currency/precision.
8. **Versioning and compatibility policies.**
9. **Rate limits/quotas** and overload responses.
10. **Data classification**/redaction for sensitive fields.
11. **Ownership, support contact, and deprecation schedule.**
12. **Availability/freshness SLOs** if consumers depend on them.

OpenAPI is a strong description format, but does not automatically verify all business invariants. For example, `amount` stays an integer after switching from whole VND to minor units; a syntax checker will miss it without semantic contracts/tests.

## 27. Example OpenAPI Contract for Order

~~~yaml
openapi: 3.0.3
info:
  title: Order API
  version: "1.0.0"
paths:
  /orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order found
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "401":
          description: Missing or invalid credentials
        "403":
          description: Insufficient permission
        "404":
          description: Order not found or intentionally hidden
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Order:
      type: object
      required: [id, status, amountMinor, currency]
      properties:
        id: { type: string }
        status:
          type: string
          enum: [PENDING, CONFIRMED, CANCELLED]
        amountMinor:
          type: integer
          format: int64
          description: Amount in minor units of the currency
        currency:
          type: string
          description: Currency code
~~~

This is an **illustrative OpenAPI snippet**. Real implementations must document OAuth2 security flows/scopes where applicable, response headers, error schemas, examples, constraints, and status transition rules. Never assume `bearerAuth` alone guarantees complete OAuth2 token validation.

### 27.1. Why Version Contracts?

Provider source code can change independently of deployed consumers. Contracts must be stored and published by **API version** with history, not merely derived from controller annotations on the latest branch.

Either contract-first or code-first works, provided CI verifies the generated spec matches the implementation and compares it against the baselines consumers currently use.

## 28. API Compatibility: Dangerous Changes

| Change | Risk of breaking consumers |
|---|---|
| Removing an endpoint/path/method | High |
| Renaming/removing a needed response field | High |
| Changing a field's type | High |
| Making an optional request field required | High |
| Changing units/semantics while keeping type | Very high, hard to catch automatically |
| Adding an enum value | Can break exhaustive switches in consumers |
| Changing meaning of HTTP status/error code | Can break retry/UX logic |
| Changing audience/scope/token policy | Can cause 401/403 errors for clients |
| Adding an optional response field | Usually compatible, though strict parsers may fail |
| Adding an optional request field | Usually low risk if default semantics are clear |
| Changing pagination cursor/sort order | Can cause duplicate or missing records |
| Suddenly lowering max payload/rate limit | Can break existing clients |

**Breaking changes are not just YAML schema diffs.** Check consumer assumptions, data meanings, security policies, and legacy client behaviors (especially mobile/public APIs).

A pragmatic policy:

- Diff new specs against **published baselines currently consumed**.
- Run provider/consumer contract verification.
- Maintain deprecation windows and usage telemetry before removing fields.
- Use **expand–migrate–contract** when consumers deploy independently.
- Never assume all services deploy simultaneously.

## 29. Consumer-Driven Contracts

In CDC, each consumer defines its expected interactions with a provider:

~~~text
Billing Consumer
    |
    | Contract: GET /orders/{id} returns
    | id, amountMinor, currency, status
    v
Versioned contract broker/repository
    |
    v
Order Provider
    |
    | Verify implementation satisfies contract
    v
Verification result tied to provider version
~~~

Pact or an equivalent testing framework can be used. What matters is not the tool name, but that:

1. Contracts are generated from or reviewed alongside consumer tests.
2. Providers verify against **those exact contracts**.
3. Results tie to **consumer version / provider version** and environment.
4. Deploy gates check **currently deployed or slated consumers**, not just the latest contract.
5. Migration plans exist for breaking changes.

Mocking consumers in isolation without verifying the real provider offers no protection against provider breaking changes.

CDC does not replace full integration tests: a provider might return the right payload shape while committing bad transactions or hiding concurrency bugs unexpressed in contract tests.

## 30. Event Contracts for Message-Driven Services

An event may be read by many consumers, persist across service versions, and carry different semantics from an HTTP response.

Example envelope:

~~~json
{
  "eventId": "evt-example-123",
  "eventType": "OrderConfirmed",
  "eventVersion": 2,
  "occurredAt": "2026-11-12T09:00:00Z",
  "aggregateId": "ORD-1001",
  "correlationId": "corr-example-123",
  "producer": "order-service",
  "payload": {
    "orderId": "ORD-1001",
    "amountMinor": 590000,
    "currency": "VND"
  }
}
~~~

Event contracts need:

- **Type/version** and schema identifier.
- **Event ID** for deduplication, **aggregate ID** for ordering/partitioning where applicable.
- **OccurredAt** with UTC/clock-skew policy.
- **Payload semantics** including units, nullability, and enums.
- **Delivery guarantees** such as at-least-once, retries, and duplicates.
- **Ordering/partition keys** and explicit warnings against assuming global ordering.
- **Consumer compatibility** and retention duration of older events.
- **Idempotency, replay, dead-letter handling, observability context.**
- **Security classification** and subscription permissions.
- **Tombstones/deletions/privacy** per data lifecycle.

**Schema-compatible does not mean semantic-compatible.** A consumer that parses the new JSON cleanly can still fail critically if monetary units changed.

## 31. Schema Registries and Compatibility Policies

With Kafka/Avro/Protobuf/JSON Schema, a schema registry or versioned schema repo can help. Common policies include **backward**, **forward**, **full**, and **transitive** variants, though exact definitions depend on the format and tool.

Mode selection must reflect reality:

- Are consumers typically upgraded before providers, or vice versa?
- Are events replayed from months back?
- Does schema evolution require default values and field numbering/aliases per format?
- Can new event types be published alongside old ones?
- Can we prevent producers from changing semantics under the same schema?
- Are ownership standards defined for shared/common schemas?

**Do not rely solely on a schema registry PASS.** It verifies structural compatibility under the engine's rules, not domain semantics such as whether `CANCELLED` implies a refund occurred.

## 32. Data Contracts for Analytics and CDC

Analytical tables produced by services also need contracts, especially with events/CDC:

~~~yaml
dataset: order-events
owner: order-domain
version: "2"
primaryKeys: [eventId]
dataClassification: internal
semantics:
  amountMinor: amount in currency minor units
  occurredAt: UTC event occurrence timestamp
quality:
  requiredFields: [eventId, orderId, eventType, occurredAt]
  uniquenessKey: [eventId]
  maxFreshnessLagMinutes: 5
  allowedLateArrivalMinutes: 10
consumers:
  - finance-reporting
  - customer-analytics
~~~

This is an **illustrative contract**, not required syntax for any specific platform.

Additional elements to define:

- System of record and reconciliation source on discrepancies.
- Nulls, defaults, missing vs. unknown.
- Timezone, precision, currency conversions.
- Dataset lineage and transformation versions.
- Watermarks, update SLAs, and reconciliation.
- Schema/semantic evolution.
- Deletes, GDPR/PII retention policies where applicable.
- Business/data owners and recipients of data quality alerts.

A data source does not become the "truth" merely by having the newest timestamp; ownership and semantics determine authority.

## 33. Error Contracts, Retries, and Idempotency Are Tightly Linked

If Order calls Payment and the request times out after the provider processed it, **the caller does not know the outcome**. A proper contract requires:

- **Idempotency key** or business operation ID with clear scope and retention.
- Mechanism to query transaction status by reference.
- Retryable errors vs. terminal errors.
- Total deadline and bounded retry budget.
- Behavior when the same key is sent with a different payload.
- Distinction among authorization, capture, settlement, and refund.
- Audit/correlation IDs for reconciliation.

Example:

~~~text
Order → Payment: Authorize 590000 VND, key=K1001
Payment provider processes operation
Network timeout before response
           |
           v
Outcome UNKNOWN
           |
           v
Lookup by idempotency/reference
           |
     +-----+-----------+
     |                 |
  Succeeded       Not found/failed
     |                 |
     v                 v
 Reconcile          Retry only
 without charging   if safe by policy
 twice
~~~

**Never standardize "retry every POST timeout up to three times."** Idempotency must be part of the contract and tested on both provider and consumer sides.

## 34. API Versioning and the Expand–Migrate–Contract Pattern

Changing from `amount` to `amountMinor` can span several releases:

~~~text
Release 1:
  Provider returns amount (legacy)

Release 2 EXPAND:
  Provider returns amount and amountMinor
  Older consumers still understand amount

Release 3 MIGRATE:
  Consumers switch to amountMinor
  Measure usage of legacy field

Release 4 CONTRACT:
  Remove amount only after compatibility horizon
  and deprecation policy permit
~~~

Never assume Release 2 allows **two fields with identical meaning** when units differ; contracts must document this explicitly with conversion tests.

For **database schemas**, apply the same pattern: add new columns, dual-write/backfill, switch readers, then drop old columns once no running version needs them.

For **events**, you can publish a new event version alongside the old one per migration plan, while ensuring consumers reading both streams do not trigger **duplicate side effects**.

**Versioning does not replace a migration plan.** Clean V1/V2 docs without consumer tracking can still break production.

## 35. Identifying and Owning Services with a Service Catalog

A useful service catalog entry includes:

~~~yaml
service: order-api
domain: ordering
team: ordering-platform
environment: production
criticality: tier-1
identity:
  workloadPrincipal: order-api-service-identity
  tokenAudience: order-api
  ingressAuth: oauth2-access-token
observability:
  serviceName: order-api
  tracePropagation: w3c-trace-context
  logsFormat: structured-json
  sloRef: order-api-availability
contracts:
  openapiRef: order-api-public-v2
  emits: [OrderConfirmed.v2]
  consumes: [PaymentOutcome.v1]
operations:
  onCall: order-rotation
  runbook: order-api-runbook
  repository: example-repository
~~~

This is an **illustrative structure**, not a required form for any specific service catalog tool. What matters is that metadata has an owner, is versioned/reviewed, and supports:

- Finding service and API owners.
- Routing alerts and incidents.
- Viewing dependency graphs and contract blast radii.
- Checking baseline standards in CI.
- Data classification and access control.
- Planning migrations when platform tooling changes.

**A service catalog must not be a stale manual registry.** Auto-sync from repos, deployments, identity providers, and contract registries where possible, with human review for business metadata.

## 36. Golden Path: Making the Right Way the Easiest Way

A developer creating a new service can start from a starter project:

~~~text
new-service/
  src/
  tests/
    security/
    contracts/
    observability/
  api/
    openapi.yaml
  events/
    schemas/
  deployment/
    helm/
  .github/workflows/
    ci.yaml
  docs/
    service.yaml
    runbook.md
    adr/
~~~

The golden path should supply out of the box:

- HTTP server middleware for authentication and authorization hooks.
- Sample issuer/audience configs without secrets.
- HTTP/gRPC client instrumentation and trace propagation.
- JSON logging and redaction.
- RED metrics and health/readiness endpoints.
- OpenAPI/event schema templates.
- Contract compatibility tests.
- Appropriate linters/SAST/SCA/IaC scans.
- Helm/Kubernetes security and resource defaults.
- Dashboard/runbook/alert routing templates.

**Do not force every domain through a centralized helper that becomes a single point of failure** when a schema, config, or lightweight SDK would suffice. A golden path is a **paved road**, offering upgrade paths and exceptions for specialized workloads.

## 37. Shared SDKs and Shared Library Risks

A platform SDK reduces duplication around:

- Initializing tracing, metrics, and structured logging.
- Verifying access tokens and building principal contexts.
- Standardizing error responses.
- HTTP client deadlines/retries/propagation.
- Contract serialization and idempotency helpers.
- Common health/readiness endpoints.

However, an oversized shared library causes:

- Multiple services forced to deploy together to upgrade versions.
- Domain logic leaking into the platform core.
- Bloated transitive dependencies and security vulnerabilities.
- A single SDK bug impacting the entire fleet at once.
- Difficulty supporting polyglot services.
- Organizational lock-in to specific framework versions.

Separate:

1. Language-agnostic **protocol contracts**.
2. **Small language-specific adapters** with semantic versioning.
3. **Automated conformance tests** so services using other SDKs still comply.
4. Clear **deprecation policies** and version support windows.
5. **Ownership/security reviews** for wide-reaching SDK changes.

**The standard is the behavior at the boundary, not forcing everyone to import the exact same JAR.**

## 38. Policy-as-Code: Verify Instead of Just Reminding

Automatable rules:

- Critical internal endpoints must enforce authentication/authorization.
- Privileged workloads blocked without an approved exception.
- Containers may not use unapproved registries/image tags.
- Services exposed via public Ingress must have TLS and an API contract.
- Breaking API changes blocked or require approval/migration plans.
- Event schemas have owners/versions/compatibility policies.
- Telemetry must not use raw URLs or user IDs as metric labels.
- Services declare owners, SLOs, and runbooks.
- No plaintext secrets in repos or CI logs.
- Service identity audiences and issuers are not misconfigured.
- Required CI jobs actually ran on the merged commit.

Encode only rules with **objective, verifiable checks**. Architectural judgments like "should this service split a bounded context?" still need architecture reviews/ADRs, not a naive linter.

## 39. CI Gates for Identity, Observability, and Contracts

A proposed pipeline:

~~~text
Pull request
    |
    +--> Compile, unit tests, static analysis
    |
    +--> Identity/security policy tests
    |      token issuer/audience/authorization negative cases
    |      secret scanning, dependency policy
    |
    +--> Observability conformance
    |      required service attributes, trace propagation
    |      logging schema, cardinality rules
    |
    +--> Contract validation
    |      OpenAPI syntax and breaking diff
    |      event schema compatibility
    |      provider/consumer verification
    |
    +--> Architecture checks
    |      ownership, boundaries, ADR triggers
    |
    v
Merge decision based on required checks
    |
    v
Build immutable artifact + SBOM/provenance
    |
    v
Staging integration tests / release gates
    |
    v
Progressive delivery + SLO monitoring
~~~

Every check needs an **owner**, remediation documentation, actionable output, and an exception policy. When a scanner or contract broker is down, the status must be **UNKNOWN/BLOCKED** per policy—never auto-PASS.

**Do not force every PR to run a 60-minute full end-to-end test** when fast checks catch risks early; tier gates by risk and run deeper suites at release or nightly.

## 40. Standards Matrix by Requirement Tier

| Standard | Critical tier | Standard tier | Verification method |
|---|---|---|---|
| Valid token issuer/audience | Required | Required when auth enabled | Negative integration tests |
| User/resource authorization | Required | Required per data access | Ownership/tenant tests |
| Workload identity/least privilege | Required | Required per trust model | Policy checks |
| Trace context propagation | Required | Recommended/required per platform | Synthetic cross-service trace |
| Structured logs + redaction | Required | Required | Log schema tests |
| RED metrics | Required | Required | Metrics smoke tests |
| SLO/alert/runbook ownership | Required | By criticality | Service catalog validation |
| Versioned API contract | Required if API exposed | Required if API exposed | OpenAPI diff |
| Event schema compatibility | Required if emitting events | Required if emitting events | Registry/provider tests |
| Idempotency/retry contract | Required if side-effecting | By operation | Fault-injection tests |
| SBOM/security scanning | Required per policy | Required per policy | Supply-chain CI |
| Multi-region DR contract | By RPO/RTO | By impact | Recovery exercises |

**Illustrative table**, not a universal mandate. Avoid "low tier needs no security" loopholes when data or threat models still demand protection.

## 41. RACI and Ownership in Platform Governance

A reference model:

| Task | Platform | Domain team | Security | SRE/Operations | Architecture review |
|---|---|---|---|---|---|
| Identity provider/workload identity primitives | R | C | A/C | C | I |
| Business API authorization | C | A/R | C | I | C |
| Telemetry pipeline/collector | A/R | C | C | R/C | I |
| Service instrumentation + SLOs | C | A/R | I | R/C | I |
| OpenAPI/event schema semantics | C | A/R | C if sensitive | I | C if cross-domain |
| Contract registry/CI framework | A/R | R for own contracts | C | I | C |
| Deprecation and migration of a domain API | C | A/R | C if policy impacted | C | C |
| Security exceptions | C | R | A | I | C when needed |
| Service on-call incidents | C | A/R | C if security incident | R | I |

**R = Responsible; A = Accountable; C = Consulted; I = Informed.** Assign one clear A per specific decision according to org structure. This table is a model only.

The platform should not be responsible for approving **payment refund semantics** when business authority lies with Payment/Finance. Conversely, domain teams must not alter cluster trust roots or mTLS policies bypassing Security/Platform.

## 42. Exception Policy: Allowing Deviations Without Abandoning Governance

Legitimate cases warrant exceptions:

- A legacy service cannot immediately migrate to OIDC.
- An offline batch job does not fit standard HTTP tracing.
- A public API must support an older version past the standard compatibility window.
- A partner requires a schema outside internal conventions.
- A service handling sensitive data cannot export certain trace attributes.

An exception should record:

~~~text
Exception ID: EXAMPLE-PLATFORM-041
Standard: workload identity profile v2
Service: legacy-report-worker
Risk: static credential used temporarily
Reason: integration migration constraint
Mitigation: restricted network + short expiry + monitoring
Owner: reporting-platform
Approver: security-policy-owner
Expiry: 2027-01-31
Migration plan: service credential federation rollout
Review cadence: monthly
~~~

This is an **illustrative template**. Never turn exceptions into **globally disabling scanners** or "legacy is permanently exempt". Require scope, owner, expiration date, compensating controls, approval, and automated expiry reminders.

## 43. Governance Lifecycle: Propose, Pilot, Publish, Migrate

A new standard should not hit all of production in a single day.

1. **Problem statement:** What risk is reduced? What concrete incidents or costs motivate it?
2. **Design RFC/ADR:** Define scope, options, and tradeoffs.
3. **Reference implementation:** Build a sample service, integration tests, and examples.
4. **Pilot:** Test with a small set of services varying in language and criticality.
5. **Documentation:** Publish required/recommended rules, how-tos, troubleshooting, and exception routes.
6. **Versioned release:** Publish profile v1 and compatibility horizon.
7. **CI enforcement:** Start advisory if needed, then harden deterministic gates on a schedule.
8. **Migration:** Starter/SDK upgrades, canaries, dashboards, and support.
9. **Measure:** Incident reduction, adoption, developer friction, scan false positives.
10. **Review/deprecate:** Retire old profiles once consumers are proven compatible with the new standard.

**Avoid big-bang rollouts** of authentication libraries, log schemas, or event schemas—they can break dozens of services simultaneously.

## 44. Versioning the Standards Profile Itself

Maintain a versioned **platform standards profile**, for example:

~~~text
platform-profile: 2026.2
  identity-profile: 2.1
  observability-profile: 1.4
  api-contract-profile: 2.0
  event-contract-profile: 1.3
  deployment-policy-profile: 3.0
~~~

Versions in this example are **fictional**, not a published external specification.

A profile can specify:

- Required fields and headers.
- Supported schema versions.
- Compatible options during transitions.
- Thresholds for security/observability/contract checks.
- Guaranteed consumer-facing behaviors.
- Corresponding conformance test suites.
- Active approved exceptions.

The service catalog tracks **adopted profile version** so Platform can gauge impact when standards evolve without forcing every service to upgrade on the same day.

## 45. Security of Observability and Contract Data

Telemetry and contract registries can inadvertently expose sensitive data:

- Request bodies holding tokens or PII.
- Response samples containing financial account IDs.
- Trace baggage carrying emails, user IDs, or session secrets.
- Labels/logs revealing confidential tenant names.
- OpenAPI examples containing real API keys.
- Event fixtures copied straight from production customer records.

Policies:

1. **Data classification:** public/internal/confidential/restricted per org taxonomy.
2. **Redaction at source/collector:** Avoid emitting secrets; never rely solely on hiding them in dashboard UIs.
3. **RBAC:** Separate viewers of business metrics from viewers of sensitive trace payloads.
4. **Retention:** Logs/traces/samples/contract fixtures retained per operational and legal obligations.
5. **Encryption:** In transit and at rest per risk profile.
6. **Cross-region processing:** Comply with data residency constraints where applicable.
7. **Incident access:** Audit views and exports of sensitive data.
8. **Deletion handling:** Data deleted per policy must not resurface from fixtures, backups, or traces.
9. **Test data:** Use synthetic or properly masked data, never copy real secrets.
10. **Supply chain:** Protect exporters, SDKs, and contract tooling.

**Full distributed traces are not worth leaking tokens or cardholder data.**

## 46. Platform Conformance Tests

A test suite applicable to every new service:

### 46.1. Identity

~~~text
[ ] Valid token with correct issuer/audience/scope accepted
[ ] Invalid signature/expired/wrong audience rejected
[ ] Cross-tenant access rejected
[ ] Untrusted user header does not grant identity
[ ] Workload identity checked at service boundary
[ ] Sensitive operations audited without token leakage
~~~

### 46.2. Observability

~~~text
[ ] One synthetic request creates a cross-service trace
[ ] Logs include trace ID where applicable
[ ] Resource identity fields match service catalog
[ ] HTTP route metric uses template not raw order ID
[ ] Error code and deployment version searchable
[ ] Collector outage is observable and bounded
[ ] Telemetry samples contain no forbidden sensitive fields
~~~

### 46.3. API/Event Contracts

~~~text
[ ] OpenAPI syntax and examples validate
[ ] Breaking diff against published/deployed baselines passes
[ ] Consumer-provider interactions verified
[ ] Event schema version and compatibility tested
[ ] Semantic invariants (currency, timestamp, status) tested
[ ] Idempotency and duplicate event handling tested
[ ] Out-of-order and late events handled per contract
[ ] Deprecation/migration evidence attached when needed
~~~

Test results must bind to a **commit/artifact version**, not merely a checkbox in a document. Cases requiring production permission verification must run in appropriate, authorized environments.

## 47. Shared Dashboards, Not One Identical Dashboard for Every Service

A dashboard template can include:

~~~text
Service Overview
  - Deployment version and region
  - Request rate/error/latency SLI
  - Active/available replicas and readiness
  - CPU/memory/GC and resource saturation
  - Downstream request latency/error/timeouts
  - Retry/circuit breaker/bulkhead metrics
  - Queue lag/DLQ (if event consumer)
  - Top errors with trace/log links
  - SLO burn rate and incident/runbook owner
~~~

Each domain adds business signals:

- Order: checkout success, failed order transitions, outbox lag.
- Payment: authorization outcomes, unknown-state count, reconciliation backlog.
- Inventory: reservation age, failed releases, negative stock invariants.
- Reporting: freshness lag, transform rejects, data quality issues.

Standards should ensure **consistent placement and semantics of core signals**, without forbidding domains from adding valuable business metrics.

## 48. Illustrative Incident: Checkout Fails After a Payment Deployment

### Symptoms

Following a Payment release, checkout 503s spike. Order logs show timeouts, yet Payment dashboards report normal CPU.

### Investigation Using Standards

1. Order SLO alert pages the right on-call owner.
2. Trace ID links Order's client span to Payment's server span or ingress boundary error.
3. `service`/`version` attributes reveal Payment just changed its image.
4. Metrics show Payment's authorization endpoint returning elevated 403s, not CPU saturation.
5. Audit/security logs show Order's workload token no longer holds an accepted scope or audience after a policy change.
6. Contract/identity profile diff exposes a skipped compatibility check.
7. Teams execute a controlled policy rollback or roll out token audience/delegation migration.
8. CI adds positive and negative tests for workload tokens and endpoint contracts.
9. Dashboards, runbooks, and consumer compatibility records are updated.

**Observation:** With unlinked logs alone, the failure looks like "Payment is slow", tempting teams to scale Payment uselessly. Identity + observability + contract standards pinpoint the exact cause and owner.

## 49. Another Incident: Valid Event Schema, Wrong Revenue on Dashboard

### Symptoms

`OrderConfirmed` events arrive in Reporting, the schema registry reports compatible, yet revenue jumps 100x.

### Illustrative Root Cause

The producer switched `amount` from whole VND to minor units while keeping the integer type. Consumers didn't update their transformations; the schema remained valid.

### Governance Lessons

- Contracts must state **units, currency, and version semantics**.
- Contract verification must include **semantic examples** with expected outputs.
- Data quality rules must detect total-amount outliers and settlement ledger mismatches.
- Consumers must have owners and receive notice of breaking behavioral changes.
- Changes should follow expand–migrate–contract rather than mutating the meaning of an active field.
- Backfill reporting corrections only after checking the source of truth, scope, and audit—never alter a financial ledger to match a dashboard.

**A schema registry does not understand business semantics; technical compatibility alone is insufficient.**

## 50. Accountability When a Shared Standard Fails

When failures occur, avoid knee-jerk reactions like "Platform team owns everything" or "Domain teams are on their own".

Examples:

| Issue | Typical primary remediation owner |
|---|---|
| Misconfigured platform identity trust root | Platform/Security |
| Order omitted object-ownership authorization | Order domain |
| Collector dropping traces due to pipeline overload | Observability platform coordinating with domains |
| Service logging raw JWTs | Service owner; Security coordinates incident |
| Breaking OpenAPI field change | Provider/domain owner |
| Consumer failed to upgrade after proper deprecation notice | Consumer owner, supported by provider |
| Registry/CI gate outage | Platform tooling owner |
| Incorrect payment amount semantics | Payment domain + affected consumers |
| Missing dashboard/alert ownership | Service owner + SRE governance |
| Overly rigid policy causing widespread bypasses | Platform/Architecture governance |

During cross-domain incidents, the incident commander coordinates mitigation, while every system needs a **technical owner, data/business owner, and policy owner** quickly discoverable in the catalog.

## 51. Adoption Metrics: Are the Standards Actually Helping?

Do not merely measure "90% of services installed the SDK" without knowing if it works.

Useful indicators:

- % of services with verified issuer/audience validation.
- % of critical APIs with object-level authorization tests.
- % of request journeys with linked traces across dependencies.
- % of logs compliant with schema/redaction policies.
- % of services with RED metrics, SLOs, and runbook owners.
- % of APIs/events with versioned contracts and compatibility gates.
- % of breaking changes caught before merge/deploy.
- Mean time to detect/resolve incidents using standard signals.
- Number of overdue policy exceptions and remediation age.
- Cardinality/ingestion cost per service tier.
- Time from service creation to first safe deployment.
- Developer feedback on golden path usability.

If CI checks generate heavy false positives and teams start looking for workarounds, improve **standard/tooling quality** rather than tightening permissions without explanation.

## 52. Phased Adoption Roadmap

### Phase 1 — Minimum Baseline

- Service catalog with owners, repos, SLOs/runbooks.
- APIs enforce issuer/audience validation and authorization tests.
- Standard JSON logs, trace context, RED metrics.
- OpenAPI/event schemas under version control.
- Secret scanning and basic CI checks.

### Phase 2 — Standardizing Boundaries

- Workload identity and least-privilege policies.
- Contract compatibility against published consumer baselines.
- Event schema registry or equivalent checks.
- End-to-end trace propagation across HTTP/messaging.
- Metric label/cardinality budgets and telemetry redaction.
- Data contracts for critical datasets.

### Phase 3 — Enforcement and Governance

- Required CI gates and service catalog integration.
- Platform starter/SDK adapters and conformance suites.
- SLOs/error budgets, alert ownership, incident runbooks.
- Time-bound exceptions with approved compensating controls.
- Deprecation tracking, impact graphs, and migration status.

### Phase 4 — Continuous Optimization

- Impact assessments before changing trust policies/schema conventions.
- Automated linking of contracts to deployed versions.
- Observability cost and sampling optimization.
- Security threat modeling and game days.
- Tracking incident reduction, developer experience, and drift.
- Phased profile migrations avoiding breaking changes.

**Do not roll out every standard simultaneously in one release.** Prioritize by risk, maturity, and team support capacity.

## 53. Checklist for a New Microservice

1. Are **service name/domain/owner** registered in the catalog?
2. Does the API enforce **trusted issuer** and resource-specific **audience**?
3. Do scopes/permissions distinguish read/write/admin/refund?
4. Do object-level and tenant-level authorization have negative tests?
5. Is workload identity scoped properly, using short-lived credentials where appropriate?
6. Are client-supplied self-asserted identity headers rejected?
7. Are secrets absent from source, logs, traces, and CI artifacts?
8. Are `service.name`/`version`/`environment` set consistently?
9. Does trace context propagate across HTTP/messaging without using trace IDs for auth?
10. Do structured logs include error codes, `trace_id`, and redaction?
11. Are RED/USE or workload-appropriate metrics emitted?
12. Do metric labels enforce bounded cardinality and route templates?
13. Are SLOs/alerts/runbooks and on-call owners clear?
14. Does OpenAPI cover security, errors, pagination, timeouts, and semantic fields?
15. Do event schemas specify versions, event IDs, and delivery/idempotency semantics?
16. Do data contracts define sources of truth and quality/freshness SLOs if needed?
17. Do compatibility checks compare against **currently deployed consumers**, not just `main`?
18. Do breaking changes have expand–migrate–contract and deprecation plans?
19. Do contract tests verify both provider and consumer assumptions?
20. Are required CI checks enforced on the exact merged commit?
21. Have runtime policies and identity/tracing exporters been verified in staging?
22. Which platform profile version is adopted, and which exceptions are active?
23. Can errors/unknown outcomes be observed without leaking sensitive data?
24. Is there clear ownership for cross-service boundaries during incidents?
25. Is there an upgrade path for SDK/standard versions without simultaneous deploys?

## 54. Checklist for the Platform Team

- Standards profiles have versions and changelogs.
- Service catalog exists with automated ownership syncing where feasible.
- Identity issuers/trust roots and signing key rotations are rehearsed.
- Workload identities have failure policies, auditing, and least privilege.
- Golden paths include real sample apps, security tests, and end-to-end tracing.
- Observability collectors/backends have SLOs, capacity, cardinality limits, and telemetry-loss alerts.
- Logging fields follow schemas and data classification policies.
- Contract registries/CI retain baselines for currently deployed versions.
- Event schema compatibility policies defined per event category.
- Exceptions carry owners, expiration dates, reviewers, and remediation plans.
- Mandatory rules have reproducible failure examples and remediation docs.
- Starters/SDKs have semantic versioning, security patch policies, and migration plans.
- SLOs/incident runbooks trace directly from alerts to the right domain owner.
- Rules are verified to be actively enforced, not merely documented.
- Track developer experience, false-positive rates, CI duration, and adoption.
- Periodic standards reviews aligned with evolving threat models/tech/architecture.

## 55. Anti-Patterns to Avoid

**1. Sharing a single static API key across all services.** Lacks per-service identity, rotation, and meaningful auditing.

**2. Trusting `X-User-Id` from the Internet.** Opens impersonation vulnerabilities if unverified at trust boundaries.

**3. Verifying JWT signatures while ignoring issuer/audience.** Accepts tokens issued for entirely different APIs.

**4. Using ID tokens to call resource APIs.** Confuses client authentication with resource access authorization.

**5. Authenticating services without object-level authorization.** Valid workloads can still read the wrong tenant's or user's data.

**6. Treating `traceparent` as proof of user authentication.** Trace context is not an identity assertion.

**7. Logging raw bearer tokens or sensitive request payloads.** Turns observability into a leak vector.

**8. Letting every service invent metric/attribute names.** Dashboards, alerts, and cross-service queries become non-reusable.

**9. Using raw paths or `orderId` as metric labels.** Cardinality explosion slows down and inflates telemetry backends.

**10. Having CPU metrics only, with no request SLOs.** Blind to user-facing failures.

**11. Tail-sampling errors and reporting trace error ratio as system error rate.** The sample is heavily biased.

**12. Changing field meaning while keeping schema/type intact.** Consumers break even when the schema registry passes.

**13. Checking contracts only against `main`.** Ignores older mobile/client versions still live in production.

**14. Using consumer mocks without provider verification.** Stubs stay green after the provider changed.

**15. Embedding cross-domain business logic inside a shared SDK.** Causes coupling and release bottlenecks.

**16. Requiring every team to wait on one board for minor changes.** Turns standardization into needless centralization.

**17. Disabling scanners globally to silence false positives.** Use scoped suppressions with owners and expiration dates.

**18. Not knowing which team owns an incident.** Missing service catalog, alert ownership, and runbooks.

**19. Applying one policy identically to all tiers regardless of threat model.** Either too lax for sensitive data or too rigid, driving workarounds.

**20. Reporting PASS when a check/tool failed to run.** Missing evidence must resolve to UNKNOWN/BLOCKED per policy.

## 56. Conclusion

**A mature microservices platform is not one where every team uses identical technology, but one where critical boundaries are trustworthy, observable, and verifiable.**

- **Identity:** Both users and workloads have clear authentication sources, audiences, access controls, and trust boundaries. Authentication never replaces authorization.
- **Observability:** Logs, metrics, and traces share context, tie to SLOs and owners, protect sensitive data, and stay cost-bounded.
- **Contracts:** APIs, events, and datasets specify both schemas and semantics, versions, compatibility rules, consumer verification, and migration policies.
- **Governance:** Golden paths, conformance tests, CI gates, catalogs, RACI matrices, and time-bound exceptions make standards work in practice without stifling domain team independence.

**Self-check question:** *When Order calls Payment after a deployment, can Payment prove which user and workload authorized the transaction, can operators trace the request across both services, and did CI catch any contract or policy changes breaking live consumers beforehand?*

An organization that can answer with **verified token/policy checks, trace evidence, contract reports, clear service ownership, and executable runbooks** has turned shared standards into real operational capability rather than mere paperwork.
