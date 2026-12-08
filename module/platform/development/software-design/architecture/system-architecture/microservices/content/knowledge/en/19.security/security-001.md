# Threat Modeling and Trust Boundaries in Multi-Service Systems

## 1. Objectives and Scope

When an application is decomposed into multiple services, a business request may traverse a browser, an API Gateway, internal services, a message broker, databases, and external providers. Every time data or a command crosses a trust boundary is a point where you must determine **who is calling, how identity is proved, what they are permitted to do, what data could be manipulated, and how the system behaves when a trust assumption fails**.

Threat modeling is a structured process for identifying attack paths, assessing consequences, and deciding on mitigations from the design stage onward. It produces a verifiable list of decisions; an infrastructure diagram or a standalone list of security technologies is not sufficient to constitute a threat model.

After studying this lesson, you will be able to:

1. Identify assets to protect, actors, data flows, and trust assumptions in a multi-service architecture.
2. Draw a Data Flow Diagram (DFD) with trust boundaries, identifying identity transitions and privilege changes.
3. Apply STRIDE to each component and each flow, including asynchronous flows.
4. Select appropriate controls based on risk, each service's responsibilities, and verifiability.
5. Maintain the threat model when the system introduces new endpoints, services, tenants, providers, or deployment mechanisms.

Running example: an ordering platform consisting of Order Service, Payment Service, Inventory Service, Notification Service, API Gateway, a message broker, and a third-party payment service provider (PSP). This example is solely to illustrate the methodology; actual boundaries and controls must be validated against the specific system.

## 2. Core Concepts

| Concept | Practical Meaning | Example |
|---|---|---|
| Asset | Data, privilege, or business property that needs protection | Order information, PSP API key, payment amount |
| Threat actor | Entity capable of causing harm, intentionally or via compromise | Malicious customer, compromised service, over-privileged staff |
| Entry point | Point receiving data or actions from another entity | REST API, webhook, topic, administrative task, CI/CD pipeline |
| Trust boundary | Place where trust level or authentication/authorization mechanism changes | Internet → Gateway; Order → Payment; service → database |
| Trust assumption | Condition being assumed to hold true | "Gateway already validated the token"; "events are published only by Order" |
| Security invariant | Property that must always hold regardless of how many services a request traverses | One tenant cannot read another tenant's orders |
| Attack path | Sequence of steps enabling an actor to achieve a harmful goal | Steal token → call internal API → access another tenant's resource |
| Mitigation | Control that reduces the likelihood or severity of damage | Audience validation, object-level authorization, egress restriction |
| Residual risk | Risk remaining after controls are in place | Distributed DoS attack can still degrade availability |

**A trust boundary is not synonymous with a network boundary.** Two pods in the same Kubernetes namespace can still have different privileges. Two tenants sharing one database still have a logical boundary. An API Gateway can authenticate a user but cannot decide on behalf of a service whether that user is authorized for each individual order. mTLS can prove workload identity, but on its own it does not prove business-level call authorization.

### 2.1. Three Types of Identity That Must Be Distinguished

- **End-user identity:** the end user, including subject, tenant, and granted groups/permissions. Do not automatically infer object access rights merely because a token is valid.
- **Workload identity:** the calling service or task, such as an identity bound to an mTLS certificate or a service-specific token. Service-to-service authorization is required.
- **Resource identity:** the order, account, warehouse, or document—which tenant and owner the object belongs to. Must be checked at access time.

A request to Payment Service may simultaneously carry the workload identity `"order-service"` and the user context `"customer-123"`. The two identities serve two distinct decisions: whether Order is allowed to call Payment, and whether the user is allowed to pay for that specific order.

## 3. Identifying Assets and Security Invariants Before Drawing Diagrams

Start from possible consequences rather than listing existing technologies.

| Asset or Invariant | Consequence if Violated | Primarily Responsible Service |
|---|---|---|
| Order owner and order tenant | Order leakage, unauthorized modification | Order |
| Transaction amount and currency | Incorrect charging, fraud | Order + Payment with a clear data contract |
| Rule: "one payment request must not charge twice" | Double charge upon retry or replay | Payment |
| Identifying info and shipping address | Personal data leakage | Order + authorized consumers |
| Inventory stock and reserved quantities | Overselling, consistency breakdown | Inventory |
| PSP call keys, webhook signing keys | Attacker forges transactions | Payment + secrets platform |
| Event authenticity and state ordering | Invalid state transitions, duplicate processing | Producer and consumer |
| Checkout availability | Orders cannot be placed even if individual services remain up | Entire checkout flow |

Write invariants in verifiable form: "Payment only accepts the amount from a confirmed order record", "Webhook must match the exact payment attempt", "Order API only returns orders belonging to the tenant in the authenticated principal", "Every payment state change has a traceable audit record".

## 4. DFD and Trust Boundary Map

### 4.1. Example Diagram

~~~mermaid
flowchart LR
    subgraph INTERNET["TB-0: Internet / untrusted clients"]
      User["Web / Mobile client"]
      Attacker["External caller"]
    end
    subgraph EDGE["TB-1: Edge"]
      GW["API Gateway"]
    end
    subgraph APP["TB-2: Internal workloads"]
      Orders["Order Service"]
      Payments["Payment Service"]
      Inventory["Inventory Service"]
      Notify["Notification Service"]
    end
    subgraph PLATFORM["TB-3: Data / event plane"]
      OrderDB[("Order DB")]
      PayDB[("Payment DB")]
      Broker[("Message Broker")]
    end
    subgraph THIRD["TB-4: Third party"]
      PSP["Payment Provider"]
    end
    User -->|"F1 HTTPS + access token"| GW
    Attacker -->|"F1 untrusted requests"| GW
    GW -->|"F2 authenticated request"| Orders
    Orders -->|"F3 mTLS + service identity"| Payments
    Orders -->|"F4 scoped DB credential"| OrderDB
    Payments -->|"F5 scoped DB credential"| PayDB
    Orders -->|"F6 publish domain event"| Broker
    Broker -->|"F7 consume"| Inventory
    Broker -->|"F8 consume"| Notify
    Payments -->|"F9 outbound TLS"| PSP
    PSP -->|"F10 signed webhook"| GW
    GW -->|"F11 routed webhook"| Payments
~~~

Boxes in the diagram aid group discussion, but **every arrow must still be treated as a transition with trust conditions**. Do not label all arrows inside a cluster as "trusted internal". Clearly separate the control plane (CI/CD, secret manager, administration) from the data plane when analyzing a real system.

### 4.2. Boundary Crossing Table

| Flow | Data / Action | Questions to Answer When Crossing the Boundary |
|---|---|---|
| F1 Client → Gateway | Token, cart, order ID | Who issued the token? Are spoofing, overload, and oversized payloads blocked? |
| F2 Gateway → Order | Identity context, read/modify order request | Does Order independently verify the principal and permissions on the specific object? Can identity headers be forged by the client? |
| F3 Order → Payment | Create payment command, amount, orderId | Does Payment identify the calling workload, validate order state, and prevent duplicate calls? |
| F4/F5 Service → DB | Queries and sensitive data | Are credentials scoped to service, schema, and operations? Are cross-tenant queries possible? |
| F6 Order → Broker | OrderPlaced, event ID, tenant, order ID | Who is allowed to publish? Does the event have schema validation, topic permissions, and integrity? |
| F7/F8 Broker → Consumer | Messages that may be duplicated, delayed, out of order | Does the consumer validate schema, independently authorize actions, and enforce idempotency? |
| F9 Payment → PSP | Charge request, PSP access key | Are target endpoints restricted, with timeouts, retry policy, and TLS verification? |
| F10/F11 PSP → Payment | Transaction status webhook | Is the signature verified over the raw body, with replay protection and transaction reconciliation? |

Also mark boundaries for **tenant A ↔ tenant B**, **operator ↔ production**, **build pipeline ↔ runtime**, **service ↔ metadata/cloud control API**, and **backup/analytics ↔ production data** if they exist. These boundaries are easily overlooked because they do not sit directly on the main checkout path.

### 4.3. How to Draw a Security-Useful DFD

1. Confirm scope and use cases: checkout, refund, address change, stock intake, report reading.
2. Draw external entities, processes/services, data stores, and directed arrows; clearly label protocol, data type, principal, and sensitivity level.
3. Explicitly mark trust boundaries where controlling entity, credential, privilege, tenant, or policy changes.
4. Record every point where one identity transitions to another: token exchange, service account, webhook, job queue.
5. For each arrow, ask whether the data source can be spoofed, tampered with, replayed, over-privileged, or used to exhaust resources.
6. Cross-check the diagram against actual call paths and operational components: admin APIs, caches, queues, object storage, tracing, cron jobs, and pipelines.

Use specific data labels. "OrderCreated {eventId, orderId, tenantId, version}" is more useful than "message". "Signed PSP webhook" is more useful than "callback".

## 5. Using STRIDE to Find Threats

STRIDE is a questioning framework across six categories; a single threat may belong to multiple categories. Apply it to each process, data store, and data flow; do not stop at the generic question "is the system secure?".

| Category | Questions in a Multi-Service System | Example |
|---|---|---|
| **S – Spoofing** | Who can impersonate a user/service/producer/webhook? | Using a token issued for Service A to call Service B because B does not check audience |
| **T – Tampering** | Where can payload/event/state be modified? | Client alters amount; consumer trusts amount without cross-checking |
| **R – Repudiation** | Can we prove who requested an action and what outcome occurred? | Failing to distinguish an automatic retry from a new payment request |
| **I – Information disclosure** | Does data leak beyond tenant/role/logs/tracing? | IDOR/BOLA via GET /orders/{id}; token appearing in logs |
| **D – Denial of service** | Can CPU, connection pools, queues, or quotas be exhausted? | One API triggers fan-out across multiple services and cascading retries |
| **E – Elevation of privilege** | Can a low-privilege entity borrow the privilege of a stronger service? | Service accepts a user-supplied URL and calls a metadata endpoint using workload credentials |

### 5.1. Attack Chains to Consider

**Path A — Cross-tenant access.** A user in tenant X holds a valid token and changes `orderId` to an ID belonging to tenant Y. Gateway accepts the token; Order only checks "logged in" and queries by ID. Result: tenant Y's order is leaked. The control must reside in Order's query/authorization logic—such as filtering by the trusted tenant and enforcing resource access policies; random IDs do not replace authorization.

**Path B — Internal identity abuse.** Notification is compromised and attempts to call Payment API. If Payment trusts every pod "on the network" or accepts tokens without audience checks, the attacker can create or modify payment requests. Dedicated workload identities, a service→action allowlist policy, proper token audience, default-deny networking, and alert logging are required.

**Path C — Asynchronous replay.** Inventory consumer receives the same `OrderPlaced` event again after a timeout. If it deducts stock on every receipt, a single order deducts stock multiple times. A unique `eventId`, an inbox/processed-events table or idempotency key, valid state transitions, and poison-message handling are required. "Exactly once" on one broker segment does not automatically guarantee exactly-once side effects across databases and PSPs.

**Path D — Forged webhook.** An attacker sends a POST reporting `"payment_succeeded"`. If Payment trusts headers or payload without verifying signature/timestamp/transaction mapping, the order can be marked paid. Verification must run on the raw request body using the PSP's mechanism, with constant-time comparison, replay protection, and reconciliation of amount, currency, and payment attempt against internal records.

## 6. Sample Threat Register

A useful threat model links **attack path → impact → control → verification evidence → owner**. The table below is an example for the team to adapt, not an exhaustive list.

| ID | Boundary / Asset | Threat and Impact | Proposed Control | Verification Evidence |
|---|---|---|---|---|
| T-01 | F2, tenant → Order | BOLA/IDOR leaks another tenant's order | Object-level authorization; query scoped to tenant from principal; audit | Test GET/PATCH on another tenant's `orderId` returns 403 or 404, no content leaked |
| T-02 | F3, Order → Payment | Workload spoofing or token used for wrong target | mTLS/workload identity, check issuer/audience, policy per service+action | Token issued to Inventory is rejected by Payment |
| T-03 | F3, payment money | Client tampers with amount/currency or order state | Payment looks up trusted snapshot/record; state machine; verify total | Tampered amount/request is rejected or untrusted value is ignored |
| T-04 | F3/F9, uniqueness | Retry causes double charge | Idempotency key bound to order/payment attempt; unique constraint; PSP idempotency | Sending the same command concurrently multiple times produces only one charge effect |
| T-05 | F6/F7, broker | Unauthorized producer publishes forged event | Identity-based topic ACL, schema validation, separate producer/consumer permissions | Workload without publish permission is rejected |
| T-06 | F7/F8, consumer | Duplicate/reordered messages corrupt state | Event ID, version/sequence, inbox, transition guard, DLQ | Duplicate or out-of-order messages do not deduct stock twice |
| T-07 | F10/F11, webhook | Forged or replayed webhook updates payment | Signature verification, timestamp/nonce, reconcile payment ID and amount | Invalid signature/expired/replayed webhook is rejected |
| T-08 | Service → DB, tenant | Unscoped tenant queries, overly broad DB privileges | Tenant-scoped query, least-privilege DB role, separate credentials | Cross-tenant query is blocked; Order role cannot modify Payment DB |
| T-09 | Workload → outbound | SSRF to metadata service/internal endpoints | Target URL validation, egress policy, block internal IPs, cloud metadata hardening | URLs to loopback, private CIDR, metadata are rejected |
| T-10 | API and queue | Fan-out/retry storm exhausts resources | Rate limit, quota, timeout, bounded retries, backoff+jitter, bulkhead, DLQ | Load test maintains connection/queue bounds and recovers from overload |
| T-11 | Logs/traces/metrics | Tokens, PII, secrets leaked via observability | Field-level masking/redaction; RBAC; retention; do not log raw tokens/bodies | Inspecting payment flow traces/logs shows no secrets |
| T-12 | CI/CD → runtime | Artifact or secret replaced, overly broad deploy rights | Artifact signing/provenance, least-privilege deploy, secret manager, environment controls | Invalid build/deploy or untrusted image is blocked |

For each item, add **status (open/mitigated/accepted), owner, due date, evidence, and residual risk**. Do not claim "mitigated" merely because a tool has been installed; there must be corresponding behavioral verification.

## 7. Designing Controls Per Boundary

### 7.1. Internet → API Gateway → Service

- Use TLS from clients; configure request size limits, rate limits, timeouts, and abuse protection at the edge. These layers reduce load but do not replace security logic inside services.
- Validate access tokens with a trusted library: valid signature and key, allowed algorithms, issuer, audience, expiration, not-before time; handle clock skew appropriately. Simply decoding JWT contents is not authentication.
- Choose an explicit identity propagation model. If the gateway forwards trusted identity headers, the backend must prevent clients from directly reaching/spoofing headers and must authenticate the upstream source; even better is using tokens verifiable at the service or a properly designed and monitored identity propagation mechanism.
- At Order, check action permissions on the **specific object**; bind tenant from the verified principal rather than a `tenantId` self-declared by the request. Separate "view order" from "refund" or "adjust price".
- Do not return stack traces, secrets, or existence details of unauthorized resources. Return 403/404 consistently per policy to avoid leaking data via response differences.

Example resource-level logic (illustrative code; depends on actual framework/repository):

~~~java
// jwt has already been verified by Resource Server for signature, issuer, audience, and expiration.
String authenticatedTenant = jwt.getClaimAsString("tenant_id");
String requester = jwt.getSubject();

// Do not take the authorization-deciding tenant from a client query parameter.
Order order = orderRepository
    .findByIdAndTenantId(orderId, authenticatedTenant)
    .orElseThrow(NotFoundException::new);

if (!policy.canReadOrder(requester, order)) {
    throw new ForbiddenException();
}
return orderViewMapper.toSafeDto(order);
~~~

Lesson: checking "valid token" is **authentication**; checking tenant and permissions on the record is **authorization**. Both are required.

### 7.2. Service → Service: Avoiding "The Internal Network Is Trusted"

- Issue a unique workload identity per service/instance; consider mTLS with managed certificate identities and automated rotation.
- At the target service, deny by default and grant permissions by caller, action, and resource scope. "Any service in the cluster" is not a narrow enough policy.
- If using tokens between services, verify issuer, audience matching the target service, scopes, and expiry. Do not blindly forward a token whose audience is another API and assume it should be accepted.
- When performing actions "on behalf of a user", explicitly specify the delegation/token-exchange model and scope limits; do not elevate a user request to admin privileges simply because a worker has a powerful service account.
- Separate credentials for Order, Payment, and Inventory; restrict direct database access across service boundaries. Communicate via APIs/events with clear contracts and authorization.
- NetworkPolicy/firewalls and service mesh are complementary layers. Object-level logic bugs still require application-level controls.

Sample policy matrix:

| Caller | Callee | Allowed Actions | Default |
|---|---|---|---|
| API Gateway | Order | `submitOrder`, `readOwnOrder` | Deny all admin APIs |
| Order | Payment | `createPaymentAttempt`, `queryPaymentStatus` | Deny refund unless via a separate flow |
| Order | Broker | publish `OrderPlaced` on owned topic | Deny publishing `PaymentSucceeded` |
| Inventory | Payment | None | Deny |
| Notification | Order | Query restricted projection or receive events | Deny modifying orders |

### 7.3. Service → Database/Cache/Object Storage

- Each service uses a dedicated DB account with least privilege; avoid shared admin accounts. Separate migration privileges from runtime privileges.
- Tenant queries must include a trusted tenant filter; consider row-level security as an additional defense layer if appropriate. Also verify that exports, reports, search indexes, and cache keys include tenant scope.
- Prevent SQL injection with parameterized queries. Restrict permissions to invoke dangerous functions, schemas, extensions, and operations.
- Encrypt data in transit and at rest according to data classification, with an operable key provisioning and rotation policy.
- Secrets must be retrieved only from a secret manager/managed identity under access control; never store them in repositories, images, logs, or environment variables printed in diagnostics.
- Backups, snapshots, analytics, and support/operator access are separate data egress paths that require trust boundary evaluation.

### 7.4. Service → Broker → Consumer

Messages arriving from a broker **are not automatically authorized requests**. A producer may be compromised, an ACL misconfigured, or an old payload replayed.

- Define event schemas and versions; validate types, size limits, enum values, and valid transitions. Avoid unsafe deserialization.
- Include `eventId`, `producer`, `occurredAt`, `aggregateId`, `tenantId`, and appropriate `version`/`sequence`. Payload fields must still be evaluated against trusted sources.
- Grant separate publish/subscribe permissions per topic and consumer group. Do not allow one service to arbitrarily emit another service's events.
- Use idempotent consumers and appropriate transaction/inbox/outbox patterns; duplicates are normal in at-least-once systems.
- Control retries, dead-letter queues, poison messages, and backpressure; protect PII in topics, DLQs, and observability systems.
- When events cross organizations/trust zones, add source-authenticity/integrity controls per contract beyond broker ACLs.

Example handling an event that may be delivered multiple times:

~~~text
on OrderPlaced(event):
    validateSchema(event)
    assert permittedProducer(event.topic, authenticatedProducer)
    assert validTenantAndState(event)
    transaction:
        if processedEvents.contains(event.eventId):
            return ACK
        applyInventoryReservationIfValid(event.orderId, event.version)
        processedEvents.insertUnique(event.eventId)
    return ACK
~~~

To avoid races, the uniqueness constraint for `eventId` and the inventory mutation must sit in one consistent transaction at the consumer; if side effects occur outside the DB, design corresponding idempotency.

### 7.5. Payment → PSP and Inbound Webhooks

- Restrict the list of allowed PSP hosts/endpoints, protect access keys, enable TLS verification, and restrict egress.
- Maintain an internal payment attempt ID, idempotency key, and valid state transitions. Retries after timeouts must query status or resume the same attempt per the PSP contract rather than automatically creating a new charge command.
- Webhooks must be verified using the PSP's official signature mechanism over the **raw body** and required headers/timestamps. Compare signatures securely; apply replay protection per PSP guidance.
- Do not trust `orderId`, `amount`, `currency`, or `status` solely because the webhook signature is valid: reconcile against the payment attempt in the DB; constrain state transitions (e.g., never transition a refunded state back to unpaid).
- Return ACK promptly and offload heavy work to idempotent processing. Maintain an independent scheduled reconciliation with the PSP to handle lost or delayed webhooks.

### 7.6. Operational Flows and Supply Chain

The threat model must cover the path releasing code/secrets to production: repository → build → artifact registry → deploy → runtime. Examine who can modify CI, runner tokens, dependencies, artifact tampering, IaC configurations, and cluster admin privileges. Minimum rules: environment-scoped deploy permissions, branch protection, provenance and dependency controls, credential rotation, and auditing of permission and configuration changes. Distinguish people who view logs from those permitted to read secrets or execute commands in production.

## 8. Prioritization and Risk Decisions

Do not pretend every threat carries the same priority. A simple approach is scoring **likelihood (L)** and **impact (I)** on a 1–5 scale, then using L × I as a screening score. This is an internal convention for relative comparison; it is not real-world probability or an absolute measure of security.

| Illustrative Score Range | Handling Approach |
|---|---|
| 15–25 | Prioritize blocking before release or require very explicit exception approval |
| 8–14 | Schedule mitigation with owner and deadline |
| 1–7 | May be conditionally accepted, tracking assumptions and re-evaluation triggers |

When scoring, consider how easily an attacker reaches the boundary, required privilege level, exploitation difficulty, data scope, financial impact, and detection/recovery capability. If a flaw has especially severe impact (such as incorrect charging or cross-tenant data leakage), priority can be raised regardless of the total score.

Examples:

- **T-01 Cross-tenant access:** easy reachability via public API, high impact; prioritize fixing object-level authorization and negative tests before release.
- **T-06 Duplicate event:** likely to happen even without an attacker, medium/high impact; idempotency is a design and correctness requirement.
- **T-10 Retry storm:** high likelihood during downstream outages; prioritize timeouts, bounded retries, queue limits, and load testing.

Each decision should record rationale, owner, existing controls, test evidence, residual risk, remediation deadline, and risk acceptor if risk remains. "WAF is enabled" or "service mesh is deployed" is not sufficient evidence that a risk has been addressed.

## 9. From Threats to Tests

Design tests from security invariants and attack paths rather than testing only happy paths.

| Test | Scenario | Expected Outcome |
|---|---|---|
| AuthN | Expired token, wrong issuer, wrong audience, invalid signature | Rejected before business logic; error code logged without leaking token |
| Object AuthZ | User in tenant A accesses `orderId` of tenant B | No data returned, no state modified |
| Workload AuthZ | Notification calls Payment's refund API | Rejected even within the same cluster |
| Payload tampering | Client modifies price/currency/`tenantId` | Amount comes from trusted source; client data cannot elevate privilege |
| Duplicate/replay | Send same `createPayment`/event multiple times, including concurrently | At most one valid side effect; consistent state |
| Event ordering | `PaymentSucceeded` arrives before `PaymentPending` | State machine rejects or handles properly per rules |
| Webhook | Invalid signature, stale timestamp, mismatched amount, unknown ID | Payment is not recorded as succeeded |
| Resource exhaustion | Many long requests, downstream timeouts, escalating retries | Rate limits, bounded queues, circuit breakers, graceful degradation |
| SSRF | URL points to localhost, private IP, metadata endpoint, redirect | Blocked at URL validation/egress after resolution and per redirect policy |
| Data exposure | Traces/logs on failed checkout | No tokens, CVV, secrets, or sensitive bodies; only necessary metadata |

Include **integration/security tests** at the responsible service, **contract tests** for inter-service communication, and **chaos/load tests** for timeouts, retries, and downstream dependencies. For high-risk items, specify which tests prove the control works; passing results only hold within the tested assumptions and scenarios.

## 10. Observability, Investigation, and Incident Response

Logs are an essential control for Repudiation and abuse detection, yet also a common leak vector for sensitive data.

- Propagate a correlation/trace ID across flows; each service logs the verified principal, caller workload, action, non-sensitive resource ID, allow/deny decision, and outcome. Avoid logging full access tokens, secrets, card numbers, or payloads containing PII.
- For delegated requests, record clearly **who requested** and **which service executed**, avoiding visibility limited to a generic service account.
- Retain audit records for payments/refunds, privilege changes, policy changes, deployments, and sensitive data access. Protect modification/deletion rights and retention periods per organizational requirements.
- Alert on spikes in 401/403 responses, services calling unexpected APIs, unauthorized publishes, invalid webhook signatures, abnormal retries, idempotency conflicts, and cross-tenant access attempts.
- Maintain runbooks to revoke exposed credentials, isolate workloads, block egress, disable routes/payment methods, perform controlled event replays, and reconcile transactions. Rehearse distinguishing an actual charge from an unknown-outcome timeout.

## 11. A 60–90 Minute Threat Modeling Workshop Process

**Inputs:** one use case, current architecture diagram, endpoint/topic list, data classification, workload permissions, operational assumptions, and domain experts. Ideally includes developers, an architect, security, and operations; small teams can run it with combined roles.

**Step 1 — Lock scope and invariants (10–15 minutes).** Pick a flow with clear consequences, e.g., "create order → reserve stock → pay". List the data/money/privileges to protect and what must never go wrong.

**Step 2 — Draw flows and boundaries (15–20 minutes).** Draw actors, services, data stores, and providers—both requests and callbacks/events. Label each arrow with data type, protocol, and identity. Mark privilege, tenant, and organizational boundaries.

**Step 3 — Identify threats via STRIDE (20 minutes).** Walk each arrow and processing node; ask whether someone can spoof the caller, tamper with data, repudiate actions, read without authorization, exhaust resources, or elevate privileges. Write scenarios with actor and outcome, e.g., "customer A changes `orderId` and reads customer B's data", rather than vague labels like "API insecure".

**Step 4 — Prioritize and assign controls (15 minutes).** Record threat ID, impact, likelihood, mitigation, service owner, deadline, and risk acceptance decisions if any.

**Step 5 — Turn into engineering work (10–20 minutes).** Each critical threat gets negative tests, implementable controls, an owner, and acceptance criteria. Store diagrams and the threat register alongside architecture docs; update them when the design changes.

Minimum output:

~~~text
Use case: Checkout
Assets/invariants: tenant isolation; payment at-most-once; order amount integrity
Diagram version: checkout-dfd-v1
Threat ID: T-04
Boundary: Order -> Payment -> PSP
Scenario: concurrent retries create multiple charges
Impact/likelihood: High / Medium
Decision: Mitigate
Control: stable idempotency key + unique payment attempt + PSP idempotency
Owner: Payment team
Verification: 50 concurrent identical retries -> one PSP charge
Residual risk: PSP outage with unknown final state; periodic reconciliation
Review trigger: change PSP provider or payment retry contract
~~~

## 12. Common Thinking Pitfalls

1. **"Gateway already authenticated, so every backend service is safe."** The gateway lacks full knowledge of per-record permissions, tenants, and business state. Authorization decisions must be enforced by the component owning the resource.
2. **"Inside the VPC/cluster is trusted by default."** A compromised workload can perform lateral movement. Every service needs explicit identity, permissions, and network limits.
3. **"mTLS solves authorization."** mTLS authenticates the workload/channel, but Payment must still check which actions the caller may perform on which objects.
4. **"Events on the broker are all valid."** A producer may be compromised and messages may be duplicated or out of order. Enforce ACLs, schemas, business authorization, and consumer idempotency.
5. **"Valid token means authorized."** Signature/issuer/audience/expiry confirm the token was meant for this service; access to `orderId` must be checked separately.
6. **"Once-delivery means one-time side effect."** Transactions across databases, brokers, and PSPs belong to different systems. Design recovery and idempotency explicitly.
7. **"Adding a security tool finishes the threat model."** Tools only matter when policies are applied, configured properly, and tested.
8. **"Diagrams only need the happy path."** Webhooks, callbacks, cron jobs, admin APIs, backups, DLQs, and CI/CD frequently create off-path attack vectors.
9. **"Reviewed once means no updates needed."** Changing services, endpoints, scopes, tenant models, providers, or auth flows must trigger a review.

## 13. Applied Exercises

### Exercise A — Boundary Analysis

An Order Service receives a user's access token and calls Payment Service using that same token. Payment only checks signature and expiration without checking audience; Payment API exposes `/refund`.

Identify: (1) how user identity and workload identity are being conflated; (2) which boundaries can be bypassed with excessive privilege; (3) what Payment must verify; (4) what test proves `/refund` cannot be invoked with a token meant for Order.

**Hint:** describe issuer/audience/scopes, workload→action policy, authorization on the payment attempt, and separate refund permissions; write a test using a validly signed token with the wrong audience.

### Exercise B — Idempotency Design

Order publishes `OrderPlaced` to the broker; Inventory consumer deducts stock and ACKs. The consumer crashes after committing the DB transaction but before sending the ACK; the broker redelivers.

Design the transaction boundary, unique key for `eventId`, duplicate detection, error handling, and observability. Explain why "retry 3 times" does not prevent deducting stock twice.

**Hint:** execute the reservation and record the processed event in the same transaction, add a unique constraint, and test redelivery. If external API calls outside the DB occur, design idempotency for those APIs.

### Exercise C — Multi-Tenancy

`GET /orders/{orderId}` sits behind an API Gateway. At the service layer, the system reads `tenantId` from the query string; order IDs are hard-to-guess UUIDs.

Identify the violated invariant, propose a query conditioned on a tenant derived from the principal, and write negative tests across two tenants. Explain why unguessable UUIDs only hinder ID guessing rather than providing authorization.

### Exercise D — Cross-Service Incident Scenario

A service is vulnerable to SSRF and has broad egress permissions. Trace the attack path from a client-supplied URL to the metadata endpoint, credentials, and Payment API. Propose defense layers in order: input/URL handling, post-resolution DNS/IP checks, network egress, metadata hardening, workload IAM, and Payment authorization.

## 14. Checklist for Applying Threat Modeling in a Real Project

- [ ] Scope, assets, security invariants, and owners are defined.
- [ ] DFD covers requests, events, webhooks, databases, third parties, admin paths, and critical pipelines.
- [ ] Every key flow specifies principal, protocol, data, and trust boundary.
- [ ] Tenant isolation, object-level authorization, and delegated actions are evaluated explicitly.
- [ ] Workload identity, audience, and service-to-service permissions follow a default-deny policy.
- [ ] Operations with side effects (money, inventory, email) have explicit idempotency/state transitions.
- [ ] Brokers, consumers, DLQs, webhooks, and retries are analyzed under loss/duplication/delay/reordering assumptions.
- [ ] Exfiltration paths, logs/traces, secrets, egress, and CI/CD are covered appropriately.
- [ ] Threat register includes owner, priority, controls, and verification tests.
- [ ] Review triggers exist when architecture, permissions, or providers change.

## 15. Summary of Actionable Knowledge

Threat modeling in microservices starts with **business invariants and flow diagrams showing trust boundaries**, and only then selects technologies. At every boundary, answer five questions:

1. **Who** is calling: which user, workload, or provider?
2. **What proof** authenticates the message's identity and intended target?
3. **What permission** authorizes the action on the exact resource/tenant?
4. **What can go wrong** if payloads are forged, duplicated, delayed, out of order, or a service is compromised?
5. **What verification** demonstrates that the protective controls actually work?

A good threat model must help system builders decide where to enforce controls, which tests to run, and who owns the residual risk.