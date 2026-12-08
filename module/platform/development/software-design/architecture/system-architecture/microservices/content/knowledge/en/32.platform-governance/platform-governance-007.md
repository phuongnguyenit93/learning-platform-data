# Distinguishing Platform Capabilities from Shared Business Logic

In a microservices architecture, teams frequently want to reuse things that look "similar" across services. Logging, tracing, secret management, CI/CD, request routing, identity verification, contract testing, event publishing, and fee-calculation rules can all appear in multiple repositories. However, **appearing in multiple places does not mean belonging to the same platform**. Putting everything "shared" into one platform or common library easily builds a distributed monolith: a change to Order or Payment forces multiple services to update in lockstep, the platform team becomes a bottleneck, and accountability for business correctness blurs.

A foundational boundary:

- **Platform capability:** a self-service technical capability with a clear contract and service level, enabling multiple teams to build, deploy, and operate software with less repetitive toil. Examples: creating new services, build pipelines, secret delivery, observability, broker provisioning, policy enforcement, developer portals.
- **Business/domain logic:** rules, states, and decisions expressing how an enterprise creates value or fulfills user commitments. Examples: refund eligibility, inventory allocation rules, pricing formulas, credit limit approvals, order approval workflows.
- **Shared business logic:** rules genuinely used across multiple product flows, yet still having **a clear owner inside a business domain**. It can be exposed via a domain service or versioned contract rather than falling by default under the Platform Team's authority.

The core question is not "how many services use this snippet?" but rather: **Who has the authority to define its meaning, who is accountable when behavior is wrong, does it change on a technical cadence or a business cadence, and can consumers upgrade independently?**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish platform capabilities, technical shared libraries, domain shared capabilities, and business rules.
2. Classify a component using decision authority, change scope, owned data, compatibility, self-service level, and failure modes.
3. Explain why pushing business rules into `common-core` or a platform starter increases coupling and erodes independent deployability.
4. Design boundaries across authentication, authorization enforcement, business authorization, feature flags, event infrastructure, and domain events.
5. Choose among shared libraries, API-backed business services, versioned reference data, contracts/schemas, and rules kept local within each bounded context.
6. Build a platform "as an internal product" with golden paths, self-service, APIs, SLOs, owners, compatibility, and support channels.
7. Design shared governance without turning the Platform Team into the decision maker for pricing, inventory, payments, and approval flows.
8. Plan how to decompose an oversized shared module so services can upgrade on independent schedules.

## 2. Four Layers Frequently Conflated

Consider this conceptual diagram:

~~~text
                        PRODUCT / USERS
                                |
              Journeys, commitments, and policies
                                |
           +--------------------+-------------------+
           |                                        |
    DOMAIN / PRODUCT TEAMS                     PLATFORM TEAM
           |                                        |
    Order, Payment, Inventory              CI/CD, runtime, observability
    Pricing, Fraud, Loyalty                secrets, broker provisioning
           |                                        |
       Domain contracts                  Platform APIs / golden paths
           |                                        |
           +--------------------+-------------------+
                                |
                     INFRASTRUCTURE / RUNTIME
~~~

In practice, distinguish at least four layers:

| Layer | Accountability question | Examples |
|---|---|---|
| Base infrastructure | Are resources secure, healthy, and operated? | Compute, network, storage, managed databases |
| Platform capabilities | Can teams consume infra/technical standards via consistent self-service interfaces? | Deploy pipelines, service catalog, telemetry SDK, secret broker |
| Shared business domain capabilities | Which business rules or entities require a single authoritative source? | Customer identity profile, pricing decisions, loyalty points |
| Business application/context | How does this user journey apply the rules? | Order checkout, cancel flow, payment capture |

Layers consume one another, yet **ownership of meaning** must not shift just because code or data is shared. For instance, the Platform Team provides secret storage; the Payment Team decides which secret calls the payment provider, its rotation window, and when legacy credentials expire in the payment flow.

## 3. A Platform Is an Internal Product, Not a "Common Folder"

A platform capability's direct customers are **the teams building and operating services**. Its primary value is reducing cognitive load and repetitive work so product teams focus on the business. A sound platform capability typically features:

- **Self-service interface:** supported API, CLI, template, portal, or declarative configuration.
- **Clear owner:** a team accountable for stability, security, evolution, and support.
- **Contract:** documented inputs, outputs, limits, errors, permissions, and versioning.
- **SLOs and support model:** availability targets, provisioning times, incident escalation.
- **Golden path:** an easy, safe default route; exceptions handled with governance.
- **Technical boundary:** no need to understand order pricing logic just to provision a namespace.
- **Lifecycle governance:** deprecation, compatibility, cost, quotas, and documentation.

If the Platform Team merely takes tickets to manually "edit service A's YAML," "deploy service B," or "create topic C," that is not true self-service—even if the team is called "platform".

Conversely, a Java library containing a discount formula used by 12 services does not turn that formula into a platform capability. It remains **a domain policy with a business owner and business risk**.

## 4. Shared Technical Primitives vs. Shared Business Decisions

Compare two requirements:

**Requirement 1:** "Every request needs a correlation ID to trace across microservices."

This is a cross-service technical need. The platform can supply the SDK/agent, propagation rules, and collector. The Order Team decides which spans represent Order's business operations without building a custom collector.

**Requirement 2:** "Any order with voucher `GOLD` receives 12% off, excluding items in campaign `BLACKOUT`."

This is a business decision. Checkout, Order, and Billing may all use it, yet it must be owned by the Pricing/Promotion domain. Platform must not claim authority to edit discount rules simply because multiple services invoke them.

A quick litmus test:

> If changing the outcome alters what a customer pays, gets approved for, gets refunded, receives, or is denied, it is usually a business decision—even if implemented as a small utility function in a library.

The platform may still provide an **execution engine** for business rules (rule engine, workflow engine, policy evaluator). The engine belongs to the platform; **rule contents, versions, approvals, and correctness accountability** stay with the business domain.

## 5. Classification Matrix for Common Components

| Component | Platform part | Domain/service owner part |
|---|---|---|
| Logging | Collectors, envelope formats, trace propagation, retention pipelines | What to log, allowed fields, business event semantics |
| Metrics/tracing | SDKs, collectors, dashboard frameworks, sampling tooling | SLIs, key spans, business outcome metrics |
| API Gateway | TLS termination, routing, rate-limit primitives, identity integration | Route behavior, API contracts, business error semantics |
| Authentication | Identity verification, token validation, machine identity | Policies governing who may access a business capability |
| Authorization | Enforcement frameworks and policy infrastructure | Who may refund, approve orders, or view domain data |
| Feature flags | Flag stores, evaluation SDKs, rollout controls, audits | When to toggle pricing/new flows, which cohorts receive changes |
| Secrets | Secret managers, delivery, rotation tooling, IAM integration | Which credentials are needed, impact of rotation on flows |
| Message brokers | Clusters, topic provisioning, encryption, quotas, ACL primitives | Event schemas, partition keys, contract retention, consumer semantics |
| Databases | Cluster provisioning, backup platforms, encryption, engine patching | Logical schemas, business invariants, query/migration semantics |
| CI/CD | Templates, artifact signing, deployment tooling, policy gates | Release readiness, canary criteria, rollback compatibility |
| Policy-as-code | Engines, rule distribution, auditing, enforcement | Meaning of business policies and change approvers |
| Pricing | Runtime/hosting if platform-provided | Pricing formulas, promotion precedence, tax/business decisions |
| Payments | Credential plumbing, observability, generic resilience | Capture/refund/idempotency ledgers, provider semantics |
| Notifications | Shared message delivery infrastructure if appropriate | Message copy, triggers, consent, sending conditions |
| Service catalog | Portal, metadata schemas, search | Accurate owners, SLOs, APIs, data classifications per service |

No row requires both teams to co-edit the same file. A clean model lets the **platform expose generic mechanisms as stable APIs**, while domains configure and own business behavior within supported limits.

## 6. Ownership Decision Questions

When evaluating a "shared" component, walk through these questions in order:

1. **Meaning:** is this a technical mechanism or a business decision?
2. **Authoritative source:** who has authority to say whether it is right or wrong?
3. **Data:** does it own business data, or merely transport/store data for others?
4. **Change cadence:** does it change on runtime/SDK upgrades, or on new campaigns, products, or policies?
5. **Divergence:** do different bounded contexts genuinely require one identical rule?
6. **Deployment coupling:** if this changes, how many services must upgrade the same day?
7. **Failure behavior:** when it fails, who chooses the fallback and bears the risk?
8. **Maturity:** is there capacity to maintain contracts, tests, versioning, and support windows?
9. **Consumption UX:** do internal users need a self-service API, an SDK, an endpoint-backed service, or just documentation?
10. **Security/compliance:** who approves rules and audits impact?

Decision logic:

~~~text
Does the component make a business decision?
    |
    +-- Yes -> Domain/Product owner
    |            |
    |            +-- Multiple contexts share one truth?
    |                  |
    |                  +-- Yes -> Domain service/contract/data product
    |                  +-- No  -> Keep rule local to each context
    |
    +-- No  -> Does it build a cross-team technical capability?
                 |
                 +-- Yes -> Platform capability or technical library
                 +-- No  -> Service-internal implementation
~~~

This diagram is a heuristic, not an absolute classifier. For example, an identity system has both infrastructure capabilities (token verification) and product logic (which account tier unlocks a feature). Separate those two parts rather than forcing all of identity under a single label.

## 7. Bounded Contexts: Same Word, Not Necessarily Same Rule

In Domain-Driven Design, one term can carry distinct meanings across bounded contexts.

Example: "Customer":

- Billing views Customer through payment methods, balances, and invoices.
- Support views Customer through tickets, support entitlements, and complaint history.
- Loyalty views Customer through reward points and membership tiers.
- Identity views User/Principal through logins and credentials.

Sharing a `customerId` field does not call for a single shared `CustomerEntity` class holding every field. A `common-customer-model.jar` quickly becomes a dependency explosion as every team adds fields or constraints.

Solutions:

- Each bounded context keeps a purpose-built internal model.
- Publish clear authoritative sources for genuinely owned attributes.
- Consuming services integrate via APIs, events, read models, or versioned contracts.
- Data mapping/anti-corruption layers preserve semantic independence.
- Prohibit cross-service database writes to preserve ownership.

**Reusing domain knowledge** may require contracts and product alignment, not sharing runtime entity classes.

## 8. When Does Business Logic Truly Need to Be Shared?

Having multiple consumers does not automatically require spinning up a new domain service. Consider at least four cases:

**Case A — Single authoritative decision source.** Pricing calculates official totals so shoppers, Order, and Billing never disagree. Pricing Service can serve as the authority; consumers call its API or receive signed/identified quotes per contract.

**Case B — Uniform rules where offline/local evaluation is permitted.** Tax or product-classification rules can ship as versioned rule packages/snapshots with a business owner, effective dates, and compatibility tests. This remains a domain artifact; the platform provides only the engine/distribution.

**Case C — Same name, different rules.** Payment and Order both validate "valid status", yet have distinct lifecycles. Forcing a shared `ValidStatus` utility blurs boundaries; keep each rule inside its own context.

**Case D — Minor technical code duplication.** Two services both parse UUIDs or `Retry-After` headers. Use a small stable technical library if maintenance is cheap; never build an RPC service just to replace one helper function.

Analyze the **required consistency guarantees**: a checkout quote may need to be persisted with the order for auditing rather than recalculated under a new campaign when invoicing without contractual agreement.

## 9. Choosing Between a Library, an API, and an Event

Different reuse mechanisms carry distinct tradeoffs:

| Mechanism | Best fit | Advantages | Risks |
|---|---|---|---|
| Shared library | Small, stable technical helpers; versioned domain rules if local eval is truly required | Zero network hop, low latency | Build/runtime coupling, multiple rule versions live simultaneously |
| Domain service/API | Single decision authority, clear state and ownership | Centralized logic updates, single audit point | Runtime dependency, latency, availability, throughput |
| Event/contract | Broadcasting state changes so consumers build read models | Temporal decoupling, async reactivity | Eventual consistency, duplicates, ordering, schema evolution |
| Rule package/data product | Offline-capable rules distributed as versioned snapshots | No per-call RPC, explicit effective dates | Propagation lag, version skew, decision explainability burden |
| Code per service | Rules varying by context | Total independence | Possible code duplication, drift if rules were actually meant to match |

For example, Pricing can issue a `Quote` carrying `quoteId`, `version`, `expiresAt`, and a monetary breakdown. Checkout stores the approved quote so Order doesn't have to pull the latest Pricing package to recompute totals. This prioritizes **a decision contract** over sharing raw implementation code.

### Never Upgrade Libraries and APIs Simultaneously Out of Convenience

If a shared rule library upgrades across 20 services on the same day, rollbacks cannot isolate root causes. Let services pin versions within a support window using a compatibility matrix and independent releases. If legal mandates require every consumer to switch rules simultaneously, treat it as a **planned business migration**, not a routine platform infrastructure push.

## 10. Example: Authentication Does Not Equal Business Authorization

A platform identity service can:

- Issue/validate tokens and prove caller identity.
- Provide workload identities, key rotation, JWKS, certificates, and session primitives.
- Standardize how services verify signatures, expiry, issuers, and audiences.
- Audit identity issuance and secret access.

Yet deciding "can this user refund order O17?" belongs to the Order/Payment domain and its product policies.

~~~text
Caller -> Gateway/Identity capability
                 |
                 v
       Authenticated principal
                 |
                 v
       Refund API (Payment domain)
                 |
                 v
  Check order/ownership/status/amount
                 |
                 v
         Allow / deny / review
~~~

Distinguish four steps:

1. **Authentication:** verify identity/channel/certificate.
2. **Technical authorization:** is the caller allowed to invoke this resource/service per IAM/scopes?
3. **Business authorization:** do order status, amount, org role, refund limits, and compliance rules allow the operation?
4. **Audit:** record why the decision was made, under which policy version, and by whom.

Platform supplies policy evaluation engines and token scopes; **the owner of refund business policies** defines and tests the rules. Never cram a `RefundLimitByCustomerTier` table into `common-auth-starter` just because it relates to authorization.

## 11. Example: API Gateways and Business Orchestration

A gateway excels at:

- TLS termination and routing.
- Authentication integration and policy-driven rate limiting.
- Request IDs, trace propagation, and access logs.
- Traffic shaping, canary routing, and network-level health checks.
- Technical quotas, payload size limits, and circuit protection.

A gateway must not become the home of full business orchestration:

~~~text
Anti-pattern:
Gateway:
  If VIP customer -> check inventory
  -> calculate voucher
  -> pick payment provider
  -> create order -> send email
~~~

That binds gateway releases to multiple teams' business rules, complicates testing, and turns the gateway into a shared runtime failure point.

A cleaner model:

~~~text
Gateway [routing/auth primitives]
             |
             v
Checkout API / BFF [product orchestration]
             |
       +-----+------+
       v            v
   Inventory      Payment
  [domain]        [domain]
~~~

A BFF (Backend for Frontend) or orchestration service belongs to product teams when it shapes user flows. The gateway remains a shared "secure front door".

## 12. Example: Event Brokers and Event Contracts

The Platform Team can operate the broker with:

- Topic/queue provisioning and quotas.
- TLS, encryption, ACLs, and network policies.
- Cluster replication, backups/DR, capacity, and failovers.
- Retry/DLQ tooling, monitoring, and schema registries.
- Guidelines for partitioning, retention, and producer/consumer compatibility.

Yet domain producers must decide:

- Which events represent public business facts.
- The meaning of `OrderConfirmed`, `PaymentCaptured`, or `InventoryReserved`.
- Schemas, optional fields, versioning, deprecation, and idempotency keys.
- Which aggregate genuinely needs strict ordering.
- Minimum retention per consumer contracts and data policies.
- When to publish and which sensitive fields are allowed in payloads.

Example:

~~~text
Platform:
  Provisions topic payment-events, configures quotas and ACLs.

Payment Team:
  Defines PaymentCaptured.v2 and invariants such as
  providerChargeId, amount, currency, paymentAttemptId.

Order Team:
  Consumer contract + handling duplicates/out-of-order events.
~~~

If every business schema field edit requires Platform Team approval despite zero infra or guardrail impact, the platform becomes a bottleneck. Conversely, if Platform enforces zero security/retention rules, owners may unintentionally compromise infrastructure. A two-sided contract solves both.

## 13. Example: Database Platforms and Data Ownership

A Database Platform team can own:

- Database-as-a-Service provisioning.
- Engine patching, storage, backups/PITR, and cluster monitoring.
- Credential/role lifecycles and encryption.
- Connection pool, query limit, and network guardrails.
- Migration tooling, schema policies, and operational support.

The Order Team still owns:

- The meaning of the `orders` table and order statuses.
- Unique business keys and transactional invariants.
- Order's schema migrations within tooling guardrails.
- Query quality, logical indexing, and product-level retention.
- State-repair rules, idempotency, and reconciliation.

**A managed database does not mean the platform owns the data.** Likewise, Platform owning object storage does not mean it defines which uploaded files satisfy a business contract.

### Avoid a "Shared Database" for Convenience

~~~text
Order service  ----\
Payment service ----> shared commerce database
Inventory service -/
~~~

If services write directly to each other's tables, a single migration forces lockstep deployments, every team holds overly broad privileges, and incident ownership vanishes. Physical database clusters may be shared if needed, but **schemas, permissions, and logical ownership** must stay cleanly isolated per bounded context; avoid shared writes.

## 14. Example: Feature Flags

Platform can supply:

- Flag store and evaluation SDKs.
- Percentage rollouts, targeting primitives, and audit history.
- Caching, fallback semantics, and propagation.
- Kill-switch/flag lifecycle, permissions, and dashboards.
- Flag evaluation SLOs and incident escalation.

Domain teams decide:

- Which cohorts get a pricing experiment, with what product sign-off.
- Campaign eligibility rules.
- Behavior when the flag service is unreachable.
- Which data states or side effects were triggered.
- When to clean up flags and retire related technical debt.

Platform supplies boolean evaluation, yet Platform must never flip an `allowRefundWithoutReview` flag company-wide merely because of a rollout template.

**Never conflate feature flags with security access control.** If a feature requires authorization, the backend must still enforce business permissions; hiding a UI button via a frontend flag is not reliable access control.

## 15. Example: Policy Engines and Policy Content

An OPA-like engine or policy decision point can be operated by Platform as a technical capability:

~~~text
Input attributes + policy bundle -> Evaluate -> Allow/Deny/Metadata
~~~

Yet policy content requires clear sources and owners:

| Policy | Typical owner |
|---|---|
| Disallow privileged containers in production namespaces | Platform/Security guardrail |
| Artifacts must carry trusted signatures before deploy | Platform/Security |
| Service-to-service API allows only specific identities | Service owner coordinating with Security |
| High-value orders require extra fraud screening | Fraud/Payment domain |
| Returns past 30 days cannot be refunded | Return/Refund domain |
| Sensitive data managed under mandatory retention | Data governance/Security with domain data owner |

One policy engine can evaluate many rule types; that **does not mean one team owns all rules**. Rule definitions need versioning, auditing, business-case tests, approval rights, and independent rollbacks.

## 16. Example: Workflow Engines

Platform Team can provide workflow orchestration infrastructure: queues, timers, persistence, retry engines, and operational UIs. Yet workflows like "loan approval," "payment confirmation," or "order return" belong to their respective product teams.

When a workflow spans domains:

- Separate the **engine/runtime** from **workflow definitions**.
- Record an owner and version for each workflow.
- Define state transitions and business invariants.
- Define backward compatibility for in-flight workflows.
- Never blindly migrate old in-flight states when updating definitions.
- Guard against unintended external side effects.

A retry framework change shipped by Platform must never silently cause payment captures to execute extra attempts without idempotency protection.

## 17. Logging/Observability: Generic Envelopes and Semantic Ownership

A telemetry platform can standardize technical envelopes:

~~~json
{
  "traceId": "abc123",
  "spanId": "def456",
  "service": "payment-service",
  "environment": "production",
  "severity": "INFO",
  "eventName": "payment.capture.completed",
  "attributes": {
    "providerStatus": "CAPTURED",
    "currency": "VND"
  }
}
~~~

Platform owns collection, retention, querying, and security redaction rules. The Payment Team owns what `payment.capture.completed` signifies, when it fires, which fields are safe to log, and how correctness SLIs are computed.

A common mistake is putting every event across Order, Payment, and Inventory into one shared `BusinessEventType` enum. Whenever one domain adds an event, the whole library releases; unrelated teams pull new versions just for importing that enum. Far better is per-domain schema/event catalogs paired with a stable platform technical envelope.

### Avoiding Unbounded Metric Cardinality

Platform provides SDKs and guardrails on metric labels and sampling, while each service decides which business metrics to emit. Never dump `productId` or `orderId` into Prometheus labels on every request simply because the platform SDK supports custom attributes.

## 18. Retries, Timeouts, and Circuit Breakers: Shared Mechanisms, Separate Policies

A resilience library can provide:

- Backoff/jitter utilities.
- Deadline propagation.
- Circuit breaker implementations.
- Token buckets and concurrency limiters.
- Metrics, trace hooks, and config schemas.

Yet **whether retrying is valid and how many times** depends on the business domain.

| Operation | Considerations |
|---|---|
| `GET` catalog | Safe to retry if idempotent within deadline budget |
| Create order | Requires idempotency key to avoid duplicate orders |
| Capture payment | Unknown outcomes require querying/reconciling; never blindly issue new charges |
| Send email | Retryable with a delivery ledger/deduplication per contract |
| Reserve inventory | Must uphold invariants and handle tokens/transactions safely |

If Platform changes a company-wide starter default to "retry every `POST` 3 times," that is a dangerous business behavior shift. Good model: platform supplies primitives; **service owners explicitly select policies** matching contracts and test timeout/retry failures.

## 19. Business Capabilities That Truly Span Services

Suppose Pricing calculates authoritative prices for a cart. Checkout, Order, Billing, and Analytics all consume the result.

A flawed approach:

~~~text
common-business.jar
  PriceRule
  PromotionRule
  CurrencyRule
  CustomerTierRule
  RefundRule

Every service upgrades in lockstep whenever a campaign changes.
~~~

Services struggle to tell which rule version ran at any instant; identical classes yield different totals across deploy windows.

An authoritative design:

~~~text
                     Pricing Team
                         |
          Pricing Service / Rule Release
                         |
                   Quote API v1
                         |
           +-------------+-------------+
           v             v             v
        Checkout        Order         Billing
           |             |             |
       quoteId        priceSnap     invoiceSnap
           |             |             |
           +--- persist version/effective date ---+
~~~

Sample payload:

~~~json
{
  "quoteId": "q-1024",
  "currency": "VND",
  "total": 250000,
  "policyVersion": "pricing-rules-2026-11",
  "expiresAt": "2026-11-12T10:30:00Z"
}
~~~

This is an illustrative model, not a complete tax/pricing spec. Its essence is maintaining a **source of truth and audit trail** for high-value business decisions instead of scattering rules across services and hoping everyone upgrades on time.

### What If the Pricing Service Fails?

Define explicit contracts: can Checkout honor an unexpired quote? Can orders proceed using cached prices? When must Checkout reject? These are Pricing/Checkout/Product decisions—never let a generic platform cache decide them automatically.

## 20. Rules That Should Stay Local to Each Bounded Context

Sometimes code duplication is far safer than forced semantic coupling.

Consider a `status` field:

~~~text
OrderStatus:
  CREATED, CONFIRMED, CANCELLED, SHIPPED

PaymentStatus:
  PENDING, AUTHORIZED, CAPTURED, REFUNDED

InventoryReservationStatus:
  REQUESTED, RESERVED, RELEASED, EXPIRED
~~~

All three share concepts like "PENDING" or "CANCELLED", yet state transitions and permissions differ completely. Never merge them into one `CommonStatus` enum forced across services.

Principles:

1. Each aggregate owns its own invariants and accountable owner.
2. Cross-context mapping belongs to integration/anti-corruption layers.
3. Expose only consumer-needed states via explicit contracts.
4. Keep internals free to evolve as long as external contracts stay compatible.
5. Where a rule truly must stay uniform, designate a single source of truth and explicit sync mechanism.

**DRY (Don't Repeat Yourself)** does not mean abstracting every similar-looking snippet immediately. Distinguish **accidental implementation similarity** from **shared authoritative knowledge**.

## 21. Common Libraries Work Only When Public Contracts Are Stable

Shared technical libraries help with trace context, serialization adapters, HTTP helpers, or test fixtures. Yet not every release should compel all services to upgrade.

Recommended rules:

- Clear public APIs and semantic versioning/compatibility policies.
- Artifacts published immutably to registries.
- Consumers pin versions independently and upgrade on their own schedules.
- Breaking changes require major bumps, migration guides, and deprecation windows.
- Never alter side-effecting defaults without clear notice.
- Separate core logic from framework-specific adapters if they evolve at different rates.
- Test source, binary, and behavioral compatibility proportionally to risk.
- Avoid bundling 20 unrelated features into one mega-starter for convenience.

### Gradle Example

~~~groovy
// order-service/build.gradle
dependencies {
    implementation 'com.example.platform:telemetry-core:1.5.1'
}

// payment-service/build.gradle
dependencies {
    implementation 'com.example.platform:telemetry-core:1.4.8'
}
~~~

Two services can run different versions as long as classpaths stay isolated and network contracts remain compatible. When a package distributes **domain rules**, the domain team owns releases and release notes must explain rule changes—not just code diffs.

## 22. Avoiding Mega-Starters That Mix Platform and Business

Anti-pattern:

~~~text
company-spring-starter
  - logging
  - authentication
  - authorization
  - HTTP retries
  - database migrations
  - CustomerTierRule
  - DiscountCalculator
  - RefundEligibility
  - payment integration
~~~

A tiny telemetry tweak can inadvertently drag in:

- Spring Boot/JDK major upgrades.
- Altered payment retry defaults.
- Modified bean graphs, security filters, or transaction behavior.
- Updated discount rules and refund eligibility.
- Forced fleet-wide upgrades in lockstep.

A cleaner split:

~~~text
Platform artifacts:
  telemetry-api
  telemetry-spring-adapter
  service-identity-client
  resilience-primitives
  deployment-templates

Domain-owned contracts:
  pricing-quote-api
  payment-public-client
  inventory-reservation-schema
  refund-policy-contract
~~~

Not every artifact needs to become a standalone microservice. The goal is clear **versioning, ownership, and compatibility boundaries** so services never have to change or deploy in lockstep.

## 23. Code Example: Separating Technical Capabilities from Business Policies

Suppose Checkout must log an audit record on every refund decision. Audit capability can expose a neutral technical interface:

~~~java
public interface AuditSink {
    void append(AuditRecord record);
}

public record AuditRecord(
        String eventType,
        String correlationId,
        String actorId,
        String resourceId,
        String outcome
) {}
~~~

Domain-layer usage:

~~~java
public final class RefundService {
    private final RefundPolicy refundPolicy;
    private final AuditSink auditSink;

    public RefundService(RefundPolicy refundPolicy, AuditSink auditSink) {
        this.refundPolicy = refundPolicy;
        this.auditSink = auditSink;
    }

    public RefundDecision decide(RefundRequest request) {
        RefundDecision decision = refundPolicy.evaluate(request);

        auditSink.append(new AuditRecord(
                "refund.decision",
                request.correlationId(),
                request.actorId(),
                request.orderId(),
                decision.code()
        ));
        return decision;
    }
}
~~~

`RefundPolicy` and `RefundDecision` are domain concepts belonging to the Refund context. `AuditSink` **never decides** whether a customer qualifies for a refund; it solely records an audit event per contract. This simplified example omits atomic persistence, fail-closed auditing, privacy redaction, and delivery guarantees.

A flawed variant:

~~~java
public final class PlatformAuditService {
    public boolean allowRefund(String tier, int daysSincePurchase) {
        return tier.equals("GOLD") || daysSincePurchase < 30;
    }
}
~~~

If this method lives in a platform audit library, Platform has accidentally taken ownership of a refund policy. Move the rule back to the Refund domain, keep the audit primitive clean, and test business policies in the proper place.

### A Note on Java Packages

Package names do not define architecture. A class in `com.company.common` can still be a domain policy; a class in `com.company.platform` querying Pricing's DB to pick vouchers is no longer pure platform. Examine **behavior and ownership**, not just folder names.

## 24. Interface Boundaries Enable Swapping Technical Implementations

A service can depend on port/capability interfaces instead of coupling directly to infrastructure SDKs:

~~~java
public interface EventPublisher {
    void publish(String topic, String key, byte[] payload);
}

public interface SecretProvider {
    String read(String logicalName);
}
~~~

Platform provides adapters targeting the concrete broker or secret manager. Domains still decide **which topic/event**, payload semantics, publishing timing, and secret usage purpose.

However, overly generic interfaces risk hiding crucial semantics: is publishing transactional, what does ACK guarantee, how do secrets reload, what are the timeouts? Public contracts must clarify delivery guarantees, security, error behavior, and versioning. Avoid creating abstractions solely to hide names like Kafka or Vault if they blind consumers when troubleshooting errors.

## 25. A Golden Path Is Not an All-Powerful Business Framework

A Java golden path can provide:

- Repository templates and Gradle/Maven baselines.
- Logging/tracing/metrics starters.
- Container builds and SBOMs/signing.
- Security/dependency scans.
- Deployment templates and readiness/liveness conventions.
- Service catalog registration.
- Secret wiring, CI/CD, and policy enforcement.
- Sample integration and contract tests.
- Runbook, on-call, and release checklist templates.

It must not prescribe by default:

- One fee-calculation rule for every product.
- One state machine for all orders and payments.
- One mandatory shared `Customer` entity.
- Automatic retries on every `POST` regardless of idempotency.
- One shared DB schema forced on every service.
- One single upgrade day forcing all services to bump dependencies.

A sound golden path **supplies sensible defaults** without stripping domains of decision authority. When a workload needs different settings due to known risks, use a governed exception workflow with an owner, audit trail, and clear review criteria.

## 26. Platform Teams Should Offer APIs Rather Than Ticket Queues

A platform capability can expose a declarative interface:

~~~yaml
apiVersion: platform.example/v1
kind: ServiceRuntime
metadata:
  name: order-service
spec:
  ownerTeam: order-team
  environment: production
  runtime: java21
  imageDigest: "sha256:<digest-from-registry>"
  resources:
    cpu: "500m"
    memory: "1Gi"
  observability:
    tracing: enabled
    metrics: enabled
  secrets:
    - reference: order-db-credentials
  exposure:
    type: internal-api
~~~

This is an **illustrative schema**, not an out-of-the-box CRD or complete Kubernetes manifest. The platform validates and provisions underlying resources, enforces policy/guardrails, and reports status.

Internal users should receive:

- Clear inputs/outputs to request capabilities.
- Traceable provisioning times and failure statuses.
- Visibility into quotas, costs, and ownership.
- Paths to roll back, update, or cancel resources.
- Links to docs/support and platform API SLOs.
- Versioning and deprecation so services are not forced into simultaneous updates.

**Platform handles the mechanics well**, while Order Team chooses product behavior and verifies API/order semantics on top of this runtime.

## 27. Platform as a Product and Developer Experience

A platform team should not merely count clusters, libraries, or templates built. Measure the outcomes teams consuming the platform actually achieve:

| Aspect | Question | Example signals |
|---|---|---|
| Onboarding | Can a new service reach production quickly and safely? | Lead time from repo creation to staging |
| Self-service | Are manual tickets needed for routine tasks? | % of provisioning without human intervention |
| Deploy | Are pipelines reliable and easy to roll back? | Deployment success, mean recovery time |
| Observability | Can owners locate traces, dashboards, and SLOs? | Time to diagnose |
| Security | Do guardrails catch violations before production? | Policy violations/remediation latency |
| Compatibility | Do platform updates force lockstep consumer upgrades? | Breaking change rate, migration counts |
| Reliability | Do platform capabilities meet their SLOs? | Availability, latency, provisioning time |
| Cognitive load | Can users understand and use the APIs? | Feedback, docs adoption, support load |
| Cost | Does the platform optimize spend while hitting SLOs? | Cost per workload/business unit |

Never rank teams using a single metric. Fewer tickets might reflect a great portal—or frustrated developers giving up on the platform. Combine direct feedback with observing actual developer journeys.

## 28. Ownership Mapping Across Platform and Domains

An illustrative model:

| Task | Platform Team | Domain Team | Security/Compliance | Product |
|---|---|---|---|---|
| Provision container runtime | Accountable/Responsible | Consumer | Consulted per policy | Informed |
| Create event broker infra | Accountable/Responsible | Defines topic needs | Consulted when needed | Informed |
| Define `OrderCreated` event schema | Tooling/standards | Accountable/Responsible | Consulted on sensitive data | Informed |
| Set discount rules | No decision authority | Accountable/Responsible (Pricing) | Consulted if risky | Participates in business approval |
| Pricing API SLOs | Provides observability | Accountable for quality definition | Consulted if regulated | Aligns on expectations |
| CI signing/admission | Provides and operates | Consumes, fixes artifact violations | Policy owner | Informed |
| Refund correctness | No decision authority | Accountable/Responsible (Refund/Payment) | Consulted per policy | Business sign-off |
| Investigate platform outage | Accountable/Responsible | Assesses service impact | Joins if security incident | Informed |
| Investigate Order API outage | Dependency support | Accountable/Responsible (Order) | Joins when needed | Assesses user impact |

RACI layouts vary by organization. What matters is **one clear decision owner per behavior**, never letting write access to a repository dictate authority.

## 29. Governance: Shared Technical Standards Without Approving Every Domain Change

Platform and governance protect the org against systemic risks: leaked sensitive data, unpatched dependencies, missing audits, missing backups, and untraceable deployments.

Effective governance focuses on **automated guardrails**:

- Least-privilege Identity/IAM.
- Image provenance, vulnerability scanning, and artifact signing.
- Network policies, encryption, and secret handling.
- Service catalog with owners, data classifications, and on-call.
- Backups/DR, retention, and compliance baselines.
- API/event contract policies and breaking-change checks.
- CI policy gates and audited exception workflows.
- SLO/incident response standards for critical services.

Governance must not:

- Force Platform Team to review every minor pricing calculation.
- Require all services to share one entity class.
- Mandate simultaneous deployments just because a common library released a new version.
- Gate every release on a manual ticket even when policy checks passed.
- Replace domain modeling with generic templates.

### Phrasing Guardrails Properly

Don't say: "Every service must run Pricing Team's exact code to deploy."

Instead say: "Any invoicing service must use a pricing decision carrying a verified source, version, audit trail, and contract-approved rounding rules." Pricing/Finance owns the business standard; Platform enforces metadata, logging, and policy gates.

## 30. Policy-as-Code and Rule Modification Rights

Policy-as-code pays off when change management is clear:

~~~text
Rule source
   |
   v
Reviewed by true owner
   |
   v
Unit/contract/impact tests
   |
   v
Versioned policy artifact
   |
   v
Distribution / Evaluation engine
   |
   v
Audit decisions + monitoring
~~~

For technical guardrails, Security/Platform may own the rules. For refund limits, Refund/Product and designated risk controls own them. Sharing an execution engine never removes the need for **rule provenance and approval history**.

Record:

- Policy ID and version.
- `EffectiveFrom`/`EffectiveTo` where applicable.
- Approvers and rationale.
- Input data contract and missing-data behavior.
- Test cases, edge cases, and expected decisions.
- Rollback plan for policy updates.
- Historical decisions evaluated under prior policy versions.

Never retroactively mutate a rule over historical transactions and recompute outcomes without explicit policy and audit records.

## 31. Versioning Platform Capabilities

The platform's goal is letting teams **consume capabilities** without forcing fleet-wide simultaneous upgrades.

Mechanisms:

1. Semantic versioning for libraries and APIs with defined public contracts.
2. Additive API changes preserving compatibility windows.
3. Support policies for prior versions.
4. Feature flags/opt-in toggles for behavioral changes.
5. Compatibility matrices across Java/Spring/SDK/runtimes.
6. Deprecation notices and migration guides instead of abrupt removals.
7. Canaries checking impact on a small consumer cohort first.
8. Pinned artifact versions/digests for reproducible builds.
9. Consumer contract tests or per-service upgrade trials.
10. Emergency security deadlines with explicit risk assessments and paths.

For instance, Order can stay on `telemetry-core` 1.4 while Payment moves to 1.6. If the library leaves network contracts unchanged, that is completely normal. Conversely, if a library update silently flips Payment's default retries from 1 to 5, treat it as a **behavioral compatibility** concern rather than a harmless bump.

## 32. Versioning Domain Capabilities

A domain service must protect API contracts, schemas/events, semantics, and historical data.

Example Pricing Quote v1 and v2:

~~~text
Pricing Quote v1:
  total, currency, quoteId

Pricing Quote v2:
  total, currency, quoteId, taxBreakdown, policyVersion
~~~

If adding optional fields and old clients ignore unknown fields, v2 can remain compatible with existing clients. Still, never assume safety from "just adding a field": test parsers, business meanings, and runtime behaviors.

A **semantic** change can break consumers even when the JSON schema is unchanged—for instance, if `total` previously included shipping and later excludes it. Domain owners must publish semantic contracts and migration paths.

Platform schema registries enforce technical structural rules; they cannot tell what financial meaning the field `total` carries.

## 33. Shared Data and Sources of Truth

Many teams rely on customer tiers, currency exchange rates, or product catalogs. Choose explicit data-sharing patterns:

- **Authoritative service:** one domain owns the data and its read/write APIs.
- **Reference data snapshot:** versioned dataset distributed to consumers.
- **Event-driven projection:** consumers build local read models from domain events.
- **Cache:** temporary data copy governed by freshness and invalidation rules.
- **Federated query:** analytics or aggregation where suitable, never granting cross-domain write rights.

Key distinction: Platform provides brokers, caches, and data pipelines; domain owners decide data correctness, valid mutations, effective windows, and consistency boundaries.

### Avoid "Common Databases" as an Integration Pattern

When Pricing and Checkout both update a `promotion_rule` table, neither holds clear decision authority. Define a Pricing API/event contract instead, even if consumers read via caches or projections to avoid tight runtime coupling.

## 34. Shared Execution Mechanics vs. Product-Specific Orchestration

A workflow scheduler or job platform can:

- Trigger scheduled jobs and execute technical retries.
- Persist task state, cap concurrency, and emit logs.
- Provision queues/workers and observability.

Yet rules like "which orders can cancel," "required steps for refunds," or "when to flag fraud" belong to domains.

Example saga across Order, Inventory, and Payment:

~~~text
OrderCreated
   |
   v
ReserveInventory
   |
   v
AuthorizePayment
   |
   +-- success --> ConfirmOrder
   |
   +-- failure --> ReleaseInventory
~~~

Platform can supply a saga framework or durable execution engine; the **Order/Checkout Team** decides ordering, failure compensation, deadlines, and transition conditions. Having a shared retry engine does not make Platform the owner of order cancellation logic.

## 35. Lifecycle Management for Platform Capabilities

A platform API or runtime follows a lifecycle:

1. **Discovery:** teams share a recurring technical pain point; measure demand and cost of toil.
2. **Pilot:** a few services trial it, measuring effectiveness and failure modes.
3. **Productize:** formalize API/contracts, security model, docs, SLOs, and support.
4. **Adopt:** provide migration guides, templates, compatibility, and self-service.
5. **Operate:** monitor availability, reliability, costs, support load, and usage.
6. **Evolve:** ship version updates without unexpected breakage; gather feedback.
7. **Deprecate:** announce timelines, support windows, and replacement paths.
8. **Retire:** verify zero remaining consumers or completed migrations.

Never mandate a platform tool company-wide after one prototype succeeds on a low-risk service. A library fitting Catalog may break Payment's strict financial invariants.

### Exception Process

A service team may need to step off the golden path for ultra-low latency, compliance, edge runtimes, or specialized data models. Exceptions should record:

- Rationale and expiration date.
- Added risk and accountable owner.
- Evidence of equivalent compensating safety controls.
- Review date and conditions for returning to the supported path.

This is not unbridled freedom; it prevents the platform from obstructing legitimate product requirements.

## 36. Team Topologies and Cognitive Load

A product team should not have to master all of Kubernetes, storage drivers, mTLS, Kafka internals, metrics collectors, and key management just to update a business rule. Platforms cut cognitive load through packaged interfaces.

Conversely, if the Platform Team owns every service's business rules, platform cognitive load explodes:

~~~text
Platform Team must know:
  Order states + Inventory quota + Pricing campaigns
  + Payment compliance + Fraud heuristics + Loyalty tiers
  + Kubernetes + IAM + CI/CD + Tracing ...
~~~

That signals misplaced boundaries. Aim for:

- Stream-aligned/domain teams focused on value delivery.
- Platform team focused on developer experience and repetitive technical plumbing.
- Enabling/specialist teams offering temporary deep-skill support.
- Documented ownership across services/platforms with clear escalation and shared incident workflows.

There is no rule equating one team to one microservice. One team can own multiple services within a bounded context. What needs minimizing is mandatory cross-team coordination for routine changes.

## 37. Economics of Abstraction: When Is Sharing Worth It?

Every shared component carries both benefits and costs:

**Potential benefits:**

- Reduced duplicate work across teams.
- Standardized security, observability, and technical usage.
- Uniform infrastructure updates within contract bounds.
- Faster onboarding and fewer common errors.
- Concentrated deep expertise where it creates real leverage.

**Potential costs:**

- Versioning, compatibility, and multi-consumer support.
- Review/approval cycles and change coordination.
- Runtime network or SDK dependencies.
- Migration and rollback overhead on breaking changes.
- Introducing a centralized failure domain.
- Blurred ownership when mixing multi-domain knowledge.

A good abstraction reduces total cost far more than the overhead it introduces. If two services share a few lines of similar code with diverging business semantics, intentional duplication is often cheaper than a "shared domain library" dragging along dozens of consumers.

## 38. Anti-Pattern 1: `common-core` Containing All Domains

~~~text
common-core:
  UserEntity
  OrderEntity
  PaymentEntity
  PriceCalculator
  RefundStatus
  InventoryQuota
  PermissionChecker
  DateUtils
  LoggingUtils
~~~

Every field added by one domain bumps `common-core`, forcing unrelated services to update dependencies. Shared entities also lock teams into identical database schemas and persistence models.

Remediation:

1. Identify the true owner and semantic meaning of every class.
2. Move domain entities/rules back into their bounded contexts.
3. Publish API/event/schema contracts for genuinely shared data.
4. Keep stable technical primitives in small, focused libraries.
5. Supply migration adapters so consumers transition incrementally.
6. Never drop legacy classes before consumers can upgrade.

## 39. Anti-Pattern 2: Platform Owning Both the Engine and Policy Decisions

Suppose Platform runs a discount rule engine and also edits "VIP gets 15% off" upon ad-hoc requests without a clear business owner.

Consequences:

- Nobody is accountable when revenue numbers go wrong.
- A technical runtime tweak alters business outcomes.
- Product lacks an audit trail of active business rules.
- Other services face forced deploys around unclear policy schedules.
- During failures, the Platform Team lacks context to design compensations.

Fix by separating:

~~~text
Policy engine/runtime --> Platform owner
Rule definitions ------> Pricing/Promotion owner
Business approval -----> Product/Finance per process
Evaluation audit ------> Shared mechanism + domain event/decision ID
~~~

When an outcome is disputed, the rule owner inspects `policyVersion`/`effectiveAt`; Platform ensures the engine executes per contract.

## 40. Anti-Pattern 3: Shared Adapter Leaking Provider Business Logic

A shared payment SDK may start out wrapping HTTP/auth. Over time it absorbs:

- Provider selection logic per order type.
- Fee and refund formulas.
- Automatic capture retries.
- Idempotency contracts and state transitions.
- Fraud-prevention rules.

If that SDK sits under Platform without a Payment owner, multiple services end up running inconsistent payment logic. Separate:

- Technical HTTP client/resilience/identity primitives: platform or technical library.
- Payment API client and domain schemas: Payment owner.
- Provider routing, capture/refund correctness, and ledgers: Payment domain service.
- Authentication/secret delivery mechanism: platform.
- External provider credential policies: Payment with Security/Platform.

Not everything in Payment must be a synchronous service call; use events/contracts matching latency and consistency needs. Yet business decision authority must remain explicit.

## 41. Anti-Pattern 4: Platform Becoming the Approval Gate for Everything

If every API field edit waits on manual Platform review, every deploy needs a ticket, and every DB migration is executed manually by a central team, services retain separate repos while losing independent delivery.

Solutions:

- Codify policies into automated checks.
- Provide self-service provisioning and deployments.
- Establish clear API/schema contracts and producer/consumer compatibility tests.
- Grant change permissions within guardrails, auditing, and separation of duties where needed.
- Escalate only high-risk changes or exceptions.
- Track SLOs for platform provisioning, CI/CD, and support response times.

The goal is not removing controls, but moving routine checks from human queues to verifiable, versioned, monitored automation.

## 42. Incident Response: Platform Failures vs. Domain Failures

Suppose Checkout SLO drops suddenly:

~~~text
Checkout user journey failing
            |
            v
Checkout owner receives/coordinates impact
            |
     +------+----------------+
     |                       |
Wrong business state      Broker cluster outage
     |                       |
     v                       v
Order/Payment team        Platform/Broker team
investigates rules/ledger restores infrastructure
     |                       |
     +-----------+-----------+
                 |
                 v
Reconcile, smoke test, safely reopen traffic
~~~

Accountability does not split by "whose class threw the exception?" An infrastructure glitch can cause duplicate payments once the broker recovers; the broker owner restores logs, Payment checks idempotency and reconciles with the external provider, and Checkout monitors the end-to-end user journey.

An incident commander coordinates across teams. **Never argue over ownership before mitigating customer harm**; clarify boundaries and runbooks post-incident wherever gaps appeared.

## 43. Platform SLOs vs. Service SLOs

Every platform capability needs its own metrics:

| Platform capability | Illustrative SLI | Not to be confused with |
|---|---|---|
| Deployment platform | % of deploy requests completing per contract | Product checkout completion rate |
| Secret manager | % of valid secret reads/rotations within deadline | Authority to approve refunds |
| Broker platform | Availability, produce/fetch latency, replication lag | Correctness of `PaymentCompleted` processing |
| Service catalog | Lookup success rate and metadata freshness | Whether a service actually has an actionable owner |
| Telemetry pipeline | % ingested without loss/within lag | Accuracy of business SLI definitions |
| Database platform | Failover/backup restore success and provisioning latency | Inventory update business rules |
| CI/CD | Pipeline availability and recovery time on platform faults | Whether a business release is functionally sound |

Service owners and Product jointly define end-to-end journey SLOs. Platform SLOs verify infrastructure dependencies meet commitments and help triage, without replacing customer-experience metrics.

## 44. Migration: Turning a Common Monolith into Owned Boundaries

Suppose 30 services import `common.jar`, which contains `Logger`, `AuthVerifier`, `DiscountRule`, `RefundPolicy`, `InventoryDTO`, and `RetryInterceptor`.

### Step 1 — Inventory Dependencies

List every class/API, consuming services, active versions, public surfaces, runtime dependencies, and frequent breakage points. Do not edit all 30 services in one massive PR.

### Step 2 — Group by Meaning

~~~text
Telemetry/Logger ----------> platform-telemetry
AuthVerifier --------------> platform-identity-sdk
RetryInterceptor ----------> resilience-primitives
DiscountRule --------------> Pricing domain
RefundPolicy --------------> Refund/Payment domain
InventoryDTO --------------> Inventory public contract
~~~

### Step 3 — Assign Owners and Contracts

Each artifact/capability receives an owner, SLOs if runtime-hosted, version policies, API/schema contracts, and support windows. Pricing/Refund require Product approval for business rules; platform requires compatibility and security baselines.

### Step 4 — Extract Additively

Publish the new artifacts while keeping temporary adapters or deprecated facades in `common.jar`. Avoid deleting classes before consumers can migrate. Test source, binary, and behavioral compatibility proportionally to risk.

### Step 5 — Migrate Consumers Incrementally

Services upgrade on their own owners' schedules: Order first, Payment next, Notification later. When moving rules behind APIs, use strangler/adapter patterns or data snapshots to avoid forcing simultaneous fleet deployments.

### Step 6 — Verify Mixed-Version Runtimes

Old and new consumers must coexist smoothly, especially across event schemas, retry policies, and rule versions. For Pricing, track effective dates and quote versions so historical prices never silently mutate.

### Step 7 — Decommission the Common Facade

Once verified zero consumers depend on it, end support per policy, archive artifacts, and update docs/catalogs. Never delete old artifacts from registries while still needed for rollbacks, audits, or permitted rebuilds.

## 45. Practical Scenario: Order, Pricing, and Platform

A team proposes putting all pricing rules, membership tiers, and HTTP retries into `company-platform-starter` so every service "shares consistent standards."

Analysis:

**Belongs to Platform:**

- Config-driven timeouts and bounded retry primitives.
- Tracing/logging, identity, credential delivery.
- Artifact publishing, CI/CD, deployment templates.
- Schema registry/tooling and compatibility checks.
- Platform capability SLOs and cost tracking.

**Needs Domain Owners:**

- Discount rules, stacking/coupon precedence.
- Membership eligibility and effective windows.
- Quote semantics, tax/currency rounding per contract.
- When to retry payment/order creation; idempotency keys and unknown outcomes.
- Rules ensuring confirmed checkout prices stay immutable afterward.

**Proposed Design:**

1. Pricing Team publishes a versioned Quote API.
2. Order persists `quoteId`, `policyVersion`, and approved total.
3. Platform supplies HTTP client, identity, telemetry, and resilience primitives without dictating business policies.
4. Checkout/Order owners select timeouts/retries per contract and test end-to-end.
5. Teams deploy independently with contract tests and support windows.
6. Rules changing by law or marketing campaign carry domain-managed approvals and effective dates.

## 46. Quick Reuse Decision Table

| Scenario | Approach to consider |
|---|---|
| Multiple services need trace IDs | Platform telemetry SDK/envelope |
| Multiple services need centralized secret management | Platform secret management service |
| Multiple services need official price calculation | Pricing domain service or versioned quote contract |
| Multiple services validate names differently | Keep inside each context if semantics differ |
| One uniform rule requires offline evaluation | Domain-owned versioned rule package |
| Multiple services need HTTP retries | Technical primitive + consumer-specific policy |
| Multiple services read customer tier | Customer/Loyalty authoritative source + cache/read model |
| Services publish events over Kafka | Broker platform + domain-owned event schemas |
| Every team needs new databases | Self-service DB provisioning + team-owned schemas |
| A service needs an approval workflow | Platform execution engine + domain-owned workflow definition |
| Multiple services share a customer JPA entity | Avoid; separate models and use API/event contracts |
| All services need unsigned-image blocking | Platform/Security admission guardrail |
| Refund policy varies by product | Refund domain, never inside a generic IAM library |

No single pattern fits every system; boundaries should reflect organizational operations, coordination costs, and true consistency requirements.

## 47. Review Checklist for Any "Shared" Component

Before placing something into the platform or a common library, ask:

1. Does it solve a repetitive technical problem or make a business decision?
2. Who is accountable if the output harms or misleads an end user?
3. Who can change the rule/contract, and when is Product approval required?
4. Does it hold internal business state or domain data?
5. If its logic changes, are consumers forced into lockstep deployments?
6. If it is a library, does it have a public API, versioning, and support window?
7. If it is a runtime service, are SLOs/owner/DR/escalation clear?
8. Can the platform supply the primitive without owning the policy content?
9. Did we consider keeping code separate when semantics diverge?
10. Do consumers need local evaluation, synchronous APIs, or async events?
11. Are data freshness/consistency contracts defined for caches/read models?
12. Are source, binary, behavioral, and wire compatibility tested?
13. Can we roll back without retroactively corrupting historical business data?
14. Are the source of truth and decision identity/version explicit?
15. Who manages secrets, IAM, quotas, audits, and exceptions?
16. Does it reduce or increase teams' cognitive load?
17. Does it introduce a new single point of failure or runtime dependency?
18. Do security and compliance decisions sit with the right approvers?
19. Are documentation, samples, migration guides, dashboards, and support ready?
20. Does the platform team genuinely treat developers as internal product users?
21. Do domain teams retain autonomy to deploy/roll back within guardrails?
22. Are costs and support windows for maintaining parallel versions budgeted?
23. When urgent security/legal updates strike, who coordinates?
24. Can safe mixed-version deployments be proven?
25. Upon deprecation, who drives consumer migration and cleanup?

## 48. Self-Study Exercises

### Exercise A — Classify 12 Capabilities

Given: `TraceCollector`, `KafkaCluster`, `PaymentRefundPolicy`, `DatabaseBackupService`, `PricingCalculator`, `OrderStateMachine`, `FeatureFlagService`, `CampaignEligibility`, `SecretManager`, `AuthTokenVerifier`, `InventoryReservationRule`, `BuildPipeline`. Classify each as platform, domain, or hybrid, naming the owner for each part.

### Exercise B — Decouple Authorization

A `common-security` SDK currently mixes JWT verification with the rule "VIP customers get 45-day refunds." Design a split separating technical identity from Refund policy, listing APIs/contracts and tests needed for incremental consumer migration.

### Exercise C — Split a Mega-Starter

A company starter bundles 15 modules, causing Checkout and Payment code to churn on every bump. Select which technical modules to extract, define public APIs, versioning/deprecation policies, and a per-service rollout plan.

### Exercise D — API vs. Rule Package

A shipping fee algorithm is used by both Checkout and Billing. Results must be auditable, and invoicing must use the rule version active at order placement. Compare a `ShippingQuote` API against a versioned rule package and specify how to persist `policyVersion`.

### Exercise E — Policy Engine

Platform Team provides a rule engine. Pricing wants to change discount stacking rules; Security wants to add an admission policy blocking unsigned images. Identify who reviews, deploys, operates the engine, handles rollbacks, and audits decisions.

### Exercise F — Event Ownership

The Kafka platform suffers an outage; `PaymentCompleted` replays and sends duplicate emails. Assign responsibilities across the broker owner, Payment producer, Notification consumer, idempotency controls, and reconciliation workflow.

### Exercise G — DB Ownership

Order and Payment both write to `customer_payment` in a shared database. Propose an incremental transition to domain data ownership while preserving API compatibility and rollback safety.

### Exercise H — Golden Path with Exceptions

The standard platform template runs JVM 21/Spring Boot. An ultra-low-latency service requires a native binary. Design an exception workflow covering guardrails, ownership, testing, security, and support instead of forcing one template.

### Exercise I — Total Cost of Abstraction

Three teams share 20 lines of UUID handling; one team proposes building a common API service to avoid duplication. Evaluate network, SLO, support, and coordination costs versus a tiny library or keeping local copies.

### Exercise J — Migrating Off `common.jar`

One artifact holds 30 consumers, 6 business rules, and 4 technical helpers. Group them by ownership, define version policies, design adapters, and schedule a phased migration avoiding any forced big-bang cutover.

### Exercise K — SLOs

The platform secret manager hits 99.99% availability, yet Checkout's SLO breaches because a secret rotation broke Payment's config. Define shared incident responsibilities, contract improvements, and rotation tests.

### Exercise L — Reference Data

`CustomerTier` is used by Loyalty, Billing, and Support, yet each interprets `GOLD` differently. Establish the source of truth, bounded-context mappings, contracts, and which rules do not belong in a common model.

## 49. Conclusion

**Platform capabilities** are broadly consumable, reliable, self-service technical mechanisms; **shared business logic** is the knowledge and decision authority of a business domain, even when many services consume its outputs. Both may share deployment tooling, CI/CD, brokers, or policy engines without merging ownership.

The sharpest distinction comes from asking: **who holds authority to define "correct," does the component own business data and decisions, and on what cadence does it change?** Platform Teams build tools, guardrails, APIs, and golden paths that make product teams independent; domain teams retain business semantics, data ownership, invariants, and consumer contracts.

With clear boundaries, teams reuse technical foundations without duplicating infrastructure while shipping business innovations on independent schedules. That is how microservices scale across **architecture, organization, operability, and value delivery**, without turning a `common-core` library or platform team into a system-wide bottleneck.
