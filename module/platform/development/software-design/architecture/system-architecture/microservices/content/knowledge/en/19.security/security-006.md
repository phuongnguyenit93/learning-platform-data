# Propagating User Identity and Preventing Confused Deputy Abuse

## 1. Context and Objectives

In microservices, a user's request typically traverses an API Gateway, orchestration services, domain services, and internal components before touching data. Each step may execute under a technical identity carrying stronger privileges than the original user. When a service uses its own privileges to perform something the user is not allowed to do, that service becomes a **confused deputy** — a trusted intermediary whose authority is abused.

For example: a user who is only permitted to view their own orders sends a request to Reporting Service. Reporting Service holds permissions to read all invoices for report generation. If it trusts a `customerId` parameter from the user and uses its broad service account to fetch another customer's invoices, the API unintentionally opens a privilege-escalation path.

This lesson aims to teach how to propagate **identity context** and **delegated authority** across service calls while preserving authentication and authorization boundaries at every resource.

After this lesson, you will be able to:
- Distinguish user identity, workload identity, and a service identity acting on behalf of a user.
- Recognize confused deputy patterns, uncontrolled token forwarding, and internal header spoofing.
- Choose identity propagation methods using audience-scoped access tokens, token exchange, or verified context across trusted hops.
- Apply least privilege, authorization at the data-owning service, tenant isolation, and delegation-chain auditing.
- Design synchronous calls and asynchronous tasks without losing permission boundaries.

## 2. Three Mandatory Questions When One Service Calls Another

Every access decision needs to know:

1. **Who initiated the request?** The authenticated human user or machine actor, e.g., `user-42`.
2. **Who is making the direct call?** The workload authenticated with its own credentials, e.g., `order-service` calling `billing-service`.
3. **What is permitted on which resource?** Action, specific resource, tenant, business conditions, and delegation limits.

The three answers can differ. That `order-service` is allowed to call an internal endpoint on `billing-service` does not mean `user-42` is allowed to read every invoice.

```text
User Alice
     |
     | API access token
     v
API Gateway  --authenticates request-->
     |
     v
Order Service (caller workload = order-service)
     |
     | call on Alice's behalf, narrow scope for order:read
     v
Billing Service (resource owner)
     |
     | check: is Alice allowed to read this invoice?
     v
Alice's invoice
```

**Authentication** proves who an entity is. **Authorization** decides whether that entity may perform a specific action. **Delegation** grants bounded rights to one party to act on behalf of another. **Impersonation** (where allowed by policy) makes the downstream system see the intermediary as the user; it demands stricter controls and should not be the default.

A validly signed token only proves the token was minted under the issuer's rules and not tampered with. It does not automatically prove the user has current rights to read a specific record.

## 3. Confused Deputy: Typical Failure Scenario

Consider this architecture:

```text
Browser → Report API → Invoice Service → Database
                    \
                     \- service credential: invoices:read:any
```

Request:

```http
GET /reports/invoices?customerId=customer-999
Authorization: Bearer <Alice's-token>
```

A dangerous implementation:

1. Report API authenticates Alice.
2. Report API reads `customerId` from the query string.
3. Report API uses a service token carrying `invoices:read:any` to call Invoice Service.
4. Invoice Service checks only the service token, then returns `customer-999`'s invoices.
5. Alice receives data she does not own.

Here Invoice Service sees a validly privileged caller, yet **does not see or enforce the initiator's permissions**. Report API becomes an abused deputy.

Fixes must be applied consistently at both ends:

- Report API restricts requests to report scopes Alice is permitted to ask for, never trusting self-declared `customerId` values.
- Credentials passed to Invoice Service carry required delegation info, or Invoice Service independently evaluates Alice's permissions.
- Invoice Service validates subject, tenant, resource owner, and requested action against trusted data.
- Narrow permissions are granted per operation, audience, and lifetime; avoid using a global admin token for all requests.
- Truly privileged access (batch admin, migrations) uses dedicated, audited paths.

**Rule:** the service owning a resource must protect that resource, even when calls arrive from the internal network.

## 4. Identities That Must Be Kept Separate

| Type | Example | Proves | Must Not Be Mistaken For |
| --- | --- | --- | --- |
| End-user identity | `sub=user-42` | Who the originating user is | Identity of the calling workload |
| Workload identity | `spiffe://prod/order-service` or service account identity | Which service/machine opened the connection | User permissions over data |
| Delegated identity/authority | Token with `sub=user-42`, `aud=billing-api`, `scope=invoice:read` | Intermediary exercising granted rights on user's behalf | Unlimited privilege because the service is trusted |
| System actor | `nightly-reconciliation-job` | Background task running under defined system authority | A fake user |
| Audit identity | `actor=order-service, subject=user-42` | Who executed and on whose behalf | Independent authentication proof |

A principal in a business model can be represented as:

```json
{
  "subject": "user-42",
  "actor": "order-service",
  "tenant": "tenant-a",
  "action": "invoice:read",
  "resourceId": "invoice-731",
  "correlationId": "req-5b20"
}
```

This JSON represents **verified post-authentication context** or an audit structure—not a header an internet client may submit and expect trusted automatically. `subject`, `tenant`, and `actor` must originate from valid authentication/authorization proof.

## 5. Trust Boundaries Across the API Gateway

The gateway is often the first public entry point: validating tokens, throttling traffic, filtering untrusted headers, and routing. However, "Gateway already authenticated" does not mean downstream services can skip all checks.

Common mistakes:

- Trusting `X-User-Id`, `X-Role`, or `X-Tenant-Id` sent by the browser.
- Trusting those same headers if attackers can hit services directly via another internal path.
- Assuming every container in the same cluster is trustworthy.
- Using unprotected role headers in place of policy decisions in the data-owning service.
- Letting the gateway forward a token issued for one service blindly to any other service.

Two deployment models are common:

**Model A — Each API verifies an access token:** each service receives a token matching its audience and validates issuer, lifetime, scopes, and related policies. High independence, requiring appropriate token issuance across downstream calls.

**Model B — Gateway verifies; internal network enforces workload identity and protected context:** Gateway strips forged headers and sets context over an authenticated, restricted channel; services verify caller/workload and enforce policy. This requires strong network boundaries, mTLS, caller-source policies, and anti-spoofing guarantees—never relying solely on "a header that looks gateway-created".

In both models, **record-level and tenant authorization** must still have a clearly accountable enforcer.

## 6. Token Forwarding and Audience: Why Blind Forwarding Fails

Access tokens are usually issued for a specific **resource server** or resource set. A token with `aud=orders-api` should not automatically be accepted by `payments-api`. If Service B accepts tokens with the wrong audience, a stolen or mis-forwarded token can be abused where it was never authorized.

Illustrative claims example:

```json
{
  "iss": "https://identity.example.org/",
  "sub": "user-42",
  "aud": "orders-api",
  "exp": 1893456000,
  "scope": "orders:read"
}
```

Orders API must verify at least:
- Signature/token validity per issuance mechanism; accept only trusted algorithms and keys.
- `iss` matches configured issuer; `aud` targets Orders API.
- `exp`, `nbf` if present, valid time window, and bounded clock skew.
- Scope/permission matches the action, plus specific resource permissions.
- Tenant constraints, token type, and revocation/introspection checks when required by contract.

**Never** manually edit a JWT to change `aud` or `scope`. That invalidates the signature and breaks the authorization model.

**Avoid** issuing a bearer token with a broad `"all-services"` audience merely to forward across every hop conveniently. That increases blast radius upon leakage and obscures caller, intent, and per-hop permissions.

## 7. On-Behalf-Of and OAuth 2.0 Token Exchange

When Order Service needs to call Billing Service on Alice's behalf, one solution is **token exchange**: Order authenticates itself as a trusted client, presents proof of the user's token to the Authorization Server, and requests a new token **scoped specifically for Billing** with limited permissions.

```text
Alice --user access token--> Orders API
                               |
                               | token exchange request,
                               | authenticate client=orders-service
                               v
                        Authorization Server
                               |
                               | delegated token:
                               | subject=Alice
                               | audience=billing-api
                               | scope=invoice:read
                               v
Orders API ----------------> Billing API
                         (new token for Billing)
```

Illustrative OAuth 2.0 token exchange request (demonstration only; exact parameters depend on the Identity Provider):

```http
POST /oauth/token
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<user-access-token>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=billing-api&
scope=invoice:read
```

The client must also authenticate as required by the Authorization Server (e.g., mTLS, private-key JWT, or valid client credentials). Never put credentials in curl examples or logs. The provider must **actually support** token exchange and delegation policies; not every IdP implements the standard identically.

The Authorization Server should enforce:
1. Verify the calling service is allowed to exchange tokens and the original user token is valid.
2. Restrict audience to Billing API.
3. Grant only scopes within the **intersection of** the user's permissions, intermediary service policy, and target resource policy.
4. Keep lifetimes short, never extending validity beyond what the source/delegation permits.
5. Include actor/delegation-chain info when needed for auditing and supported by the token profile.

**Billing API still checks invoice ownership.** A token carrying `invoice:read` does not necessarily allow reading every invoice in the tenant.

If an organization uses a BFF, edge token translation, or another protocol, the objective remains separating tokens by audience and bounding authority across every hop.

## 8. Preventing Impersonation via Headers and Request Context

Many applications pass internal context using headers:

```http
X-User-Id: user-42
X-Tenant-Id: tenant-a
X-Caller-Service: orders-service
```

These headers **can be forged by clients** over public HTTP. To use header-based internal context safely, enforce at a minimum:

- Edge/Gateway strips all externally supplied context headers before injecting internal values.
- Only authenticated callers may send context downstream; mTLS proves channel workload identity, combined with service-to-service authorization.
- Downstream rejects calls not crossing a valid trust boundary or callers absent from the endpoint's allowlist.
- Identity values are bound to verified tokens or signed/protected under internal mechanisms with expiry, audience, and replay protection as needed.
- Never allow services to elevate privileges by adding `X-Is-Admin: true` or altering tenants arbitrarily.
- Across every trust boundary, define explicitly who may assert `subject` and which claims may traverse.

`ThreadLocal` or request-scoped context only passes data **within a single process**. It provides no network-wide authentication proof. In async executors, thread pools, or Reactor, apply explicit propagation while keeping lifetimes bounded and preventing cross-request data leaks.

## 9. mTLS and Workload Identity: Protecting Hops, Not Replacing User Authorization

**Mutual TLS (mTLS)** allows both ends of a connection to verify each other's certificates. With workload identities (e.g., managed by a service mesh or certificate authority), Billing knows it is communicating with Orders Service.

However:

```text
mTLS proves:       caller is orders-service.
User token proves: subject is user-42, token validly issued.
Policy decides:    is user-42 allowed to read invoice-731?
```

Never infer "Orders Service may read every invoice" from "Orders Service has mTLS". Service-to-service policies restrict who can call which endpoints, while business logic enforces resource-level authorization.

Combining mTLS with delegated tokens enables sender-constrained tokens bound to the client when supported by the IdP and resource server. That provides stronger protection than plain bearer tokens, though it requires aligned configuration from issuer to consumer.

Avoid rules like "internal means skip auth", because internal connections can stem from compromised services, SSRF, or misconfigured workloads.

## 10. Authorization at the Data-Owning Service

Authorization typically spans multiple layers:

| Layer | Typical Decision |
| --- | --- |
| Gateway | Valid token? Rate limits? Public route? |
| Service ingress | Caller workload permitted on endpoint? Token has right audience and scopes? |
| Domain/application | User permitted to perform action in current business state? |
| Data access | Query enforces mandatory tenant, owner, or policy predicates? |

Bad example:

```sql
SELECT * FROM invoices
WHERE invoice_id = :invoiceId;
```

If `invoiceId` is supplied by Alice and the service holds credentials to read the entire table, this query leaks data (IDOR/BOLA).

Safer example when users may only read their own invoices:

```sql
SELECT invoice_id, total_amount, status
FROM invoices
WHERE invoice_id = :invoiceId
  AND tenant_id = :verifiedTenantId
  AND owner_user_id = :verifiedUserId;
```

`verifiedTenantId` and `verifiedUserId` must come from verified context, **never directly** from untrusted query/body parameters. If business rules allow an accountant to view department invoices, build explicit role and organizational-scope policies rather than dropping owner predicates whenever `"admin"` appears.

For complex rules, a central Policy Decision Point (PDP) or authorization library can evaluate decisions; however, the data-owning service must still supply complete attributes, enforce results, and block alternate data bypasses.

## 11. Multi-Tenancy and Intermediary Privileges

**Tenant isolation** is a critical boundary. A service holding credentials to read an entire database must never let a caller pick an arbitrary tenant without authorization.

Scenario:
- Alice belongs to `tenant-a`.
- URL targets `/tenants/tenant-b/invoices`.
- Report Service calls Invoice Service on Alice's behalf using a strong service token.
- Invoice Service trusts the URL tenant and returns `tenant-b`'s data.

Prevent this defect by:

1. Obtaining the verified tenant from identity/session or a trusted membership source.
2. Checking that Alice belongs to the requested tenant and holds permissions there.
3. Passing the tenant in a protected delegated context or having the resource service look up memberships itself.
4. Applying mandatory tenant predicates in DB queries; treat Row-Level Security (RLS) as defense in depth.
5. Re-checking permissions for sensitive actions when membership or roles could change while a token remains valid.

Never key caches solely by `tenantId` while omitting `subject`, role, policy version, or relevant scope, or one user's cached result can be served wrongly to another user.

## 12. Background Services and Async Flows: Do Not Impersonate Users Blindly

Message brokers, batch jobs, and event handlers frequently run after the HTTP request has finished. User access tokens may expire before consumers execute; putting raw tokens in queues also risks credential leakage and replay.

Instead, events should carry **minimal business data and verified metadata**, for example:

```json
{
  "eventType": "InvoiceRequested",
  "operationId": "op-721",
  "tenantId": "tenant-a",
  "requestedBy": "user-42",
  "authorizationDecisionId": "authz-993",
  "requestedAt": "2026-11-12T00:00:00Z"
}
```

Producers must authenticate and authorize before emitting events. Consumers verify event provenance via broker controls, validate schema and tenant, and verify permissions **appropriate at execution time** if the action requires still-valid authority. An allow decision at enqueue time does not unconditionally authorize operations hours later.

Common patterns:
- **Service authority:** job performs a system operation with dedicated, narrow permissions audited under a system actor; `requestedBy` is metadata only.
- **Delegated authorization:** job holds an appropriately bounded, time-limited grant/capability verified upon consumption.
- **Re-authorization:** consumer queries policy systems at runtime if membership, state, or risk may have changed.

Never emit raw bearer tokens into events, logs, traces, or dead-letter queues. On event retries, preserve the `operationId`/idempotency key to prevent duplicate processing and bind outcomes to the same business action.

## 13. Design Decisions: Context Propagation, Authorization, and Audit

A contract for an Order-to-Billing call might specify:

```text
Operation: GET /internal/invoices/{id}
Caller service: order-service (workload authenticated)
Delegated subject: user with invoice:read permission
Token audience: billing-api
Scope: invoice:read
Resource check: invoice.tenant == subject.tenant
                and subject is authorized for invoice.id
Deadline: from originating request
Audit: actor, subject, tenant, invoiceId, decision, traceId
```

This is an end-to-end contract; all implementing layers must align. Never let the Gateway team assume Billing checks ownership while Billing assumes the Gateway checked ownership.

Distinguish:
- **Audit trail:** who requested, who called on their behalf, which permissions were used, which resources were touched, allow/deny outcomes.
- **Distributed tracing:** service traversal, latency/errors, correlation ID; can link to audits but should omit tokens and unnecessary personal data.
- **Business logs:** order/invoice states; never treat them as sole authorization proof.

For administrative capabilities acting on behalf of others, policies should enforce explicit scopes, reasons, short durations, approval workflows where needed, and audit records separating user and actor.

## 14. Multi-Layer Verification Example

Suppose Alice calls:

```http
GET /orders/order-83/receipt
Authorization: Bearer <access-token-for-orders-api>
```

A sound flow works as follows:

1. Gateway routes to Orders API; Orders validates a token with `aud=orders-api`, subject Alice, and order-read permission.
2. Orders checks ownership of `order-83` and Alice's tenant; rejects immediately if unauthorized.
3. Orders needs the invoice from Billing; Orders obtains a delegated token for `billing-api`, scope `invoice:read`, subject Alice.
4. Billing verifies both caller workload Orders and the delegated token, checks audience/scope, and verifies Alice's rights on the invoice tied to `order-83`.
5. Billing returns only fields required for the receipt (data minimization); Orders returns the result.
6. Both services write audit records sharing the correlation ID without logging bearer tokens.

Pseudocode at Billing illustrating check ordering:

```java
ReceiptData readInvoice(String invoiceId, AuthContext context) {
    requireTrustedCaller(context.workload(), "orders-service");
    requireAudience(context.token(), "billing-api");
    requireScope(context.token(), "invoice:read");

    Invoice invoice = repository.findById(invoiceId)
        .orElseThrow(NotFoundException::new);

    if (!policy.canReadInvoice(
            context.subject(),
            context.verifiedTenant(),
            invoice)) {
        throw new AccessDeniedException("Not authorized");
    }
    return ReceiptData.from(invoice);
}
```

This is **design pseudocode**, not direct framework APIs. `AuthContext` is constructed solely by trusted authentication middleware. To avoid disclosing record existence to unauthorized users, the API may return `404` instead of `403` per contract—never skipping authorization checks as a result.

## 15. Failure Modes and Mitigations

| Failure Mode | Why Dangerous | Mitigation |
| --- | --- | --- |
| Skipping `aud` check | Token meant for another API is misused elsewhere. | Each resource server verifies audience, issuer, and scope. |
| Forwarding raw user tokens across every hop | Widens credential exposure and grants excessive scopes. | Exchange or mint narrowly scoped target tokens. |
| Trusting `X-User-Id` alone | Clients or workloads can spoof headers. | Strip headers at edge; verified context over protected channels. |
| Broad service account used for user requests | Confused deputy reads/writes other users' data. | Bind subject, tenant, resource, and action; isolate system flows. |
| Authorization checked only at Gateway | Internal endpoints and data layers can be bypassed. | Enforce checks at the resource-owning service. |
| Trusting tenant from URL/body | Cross-tenant data leak. | Match verified membership; tenant-scoped queries. |
| Putting access tokens into messages | Tokens expire, leak in brokers/DLQs, or get replayed. | Minimal event metadata, bounded capabilities, or re-authorization. |
| Caching decisions without resource/tenant | Wrong allow decision served for another object. | Context-complete cache keys, proper TTL/invalidation. |
| Logging user without logging actor | Cannot trace which service executed the action. | Audit both subject, actor, and decision. |
| Sending full JWTs into telemetry | Leaks bearer tokens in logs/traces. | Redaction; log only non-sensitive identifiers. |

## 16. Scenario-Based Security Testing

**Scenario A — Header spoofing:** call the public Gateway with `X-User-Id: admin` alongside Alice's token. Verify the backend sees only Alice from verified sources. Attempt calling internal endpoints directly from an unauthorized workload; must be denied.

**Scenario B — Wrong audience:** send a valid token carrying `aud=orders-api` to Billing API. Must be rejected despite a valid signature.

**Scenario C — IDOR:** Alice alters `invoiceId` to Bob's invoice in the same tenant. Billing still denies or returns not found per non-disclosure policy.

**Scenario D — Cross-tenant:** Alice uses a `tenant-a` token to access a `tenant-b` URL. Verify predicates and policies block at both business and data layers.

**Scenario E — Confused deputy:** Reports Service holds strong service credentials; Alice's report targets another customer's resource. Verify original user permissions are enforced and service credentials cannot be leveraged.

**Scenario F — Token exchange:** attempt to request a broader audience/scope than allowed for user and caller; Authorization Server refuses. Tokens meant for Billing must not be accepted by Orders API or Payments API when audience mismatches.

**Scenario G — Asynchronous:** user's permissions are revoked after enqueuing but before job execution. Verify the job follows chosen policy: re-authorization or time-bounded capability, never accidentally executing with an expired user token.

Each test must verify **access outcome**, **side-effect count**, **audit decisions**, and **absence of tokens in logs**. Policy unit tests are necessary yet do not replace integration tests across Gateway, services, and data layers.

## 17. Exercises

**Exercise 1 — Trace the identity chain.** Build the flow `Client → Gateway → Checkout → Payment`. At each hop, specify subject, calling workload, token audience, scope, and where payment permissions are checked. Identify one spot where a confused deputy could arise.

**Exercise 2 — Prevent BOLA.** An endpoint `GET /documents/{id}` uses a service account permitted to read the whole table. Write access conditions using `verifiedUserId`, `verifiedTenantId`, resource owner, and team collaboration policy.

**Exercise 3 — Select a delegation mechanism.** Orders must call Shipping on a user's behalf, yet Shipping rejects Orders' token. Explain how token exchange limits audience and scopes; list requirements on the Authorization Server, caller authentication, and audit chain.

**Exercise 4 — Design a worker.** A user requests a data export returning minutes later. Specify the fields included in the event, permissions checked at enqueue and consume time, handling if the user loses permissions mid-flight, and how to avoid storing bearer tokens.

**Exercise 5 — Threat modeling.** List bypass paths: direct pod access, header spoofing, leaked service token, SSRF, mis-scoped tenant cache, and wrong-audience token. For each, specify controls at edge, network, resource service, and data layer.

## 18. Key Takeaways

- **User identity, calling workload, and delegated authority are three distinct concepts.** Never collapse them into one `"user"` header.
- **Confused deputy happens when a service uses its elevated privileges to fulfill a request the initiator lacks authority to make.**
- Tokens must enforce **issuer, audience, scope, lifetime**, and appropriate policy; delegated tokens should be narrower than root privileges.
- **mTLS authenticates service-to-service channels**, never replacing user authorization on resources.
- **The data-owning service must check subject, tenant, resource, and action**; the Gateway is not the sole defense boundary.
- For events and background jobs, pass **verified context and operation IDs** rather than storing or forwarding raw bearer tokens.
- Audit records must reveal **who initiated, which service acted on their behalf, which decision applied, and which resource was affected**.

### Further Reading

- OAuth 2.0 Framework — RFC 6749: https://www.rfc-editor.org/rfc/rfc6749
- OAuth 2.0 Token Exchange — RFC 8693: https://www.rfc-editor.org/rfc/rfc8693
- OAuth 2.0 Bearer Token Usage — RFC 6750: https://www.rfc-editor.org/rfc/rfc6750
- JSON Web Token Best Current Practices — RFC 8725: https://www.rfc-editor.org/rfc/rfc8725
- OAuth 2.0 Token Introspection — RFC 7662: https://www.rfc-editor.org/rfc/rfc7662
- OWASP API Security Top 10: https://owasp.org/API-Security/

These RFCs and guides provide a shared vocabulary. Token exchange support, claim formatting, and policies in specific Identity Providers must still be verified against actual implementations.
create payment for U's order with a valid delegated token | Allowed per business rules; audit records subject U and actor Order Service. |
| User U changes `orderId` to V's order in the same tenant | Denied by resource ownership, even with `payments.charge` scope. |
| User U sends `tenantId` of another tenant | Denied; body/route never treated as authority grant. |
| Client adds `X-User-Id: admin`, `X-Roles: ADMIN` | Stripped/untrusted; request gains no elevated privilege. |
| Validly signed token with Orders `aud` sent to Payments | Payments rejects. |
| Wrong issuer, expired, not-yet-valid, or invalid signature token | Rejected before business operation. |
| Inventory Service uses service credential to call Payments Refund | Denied because workload lacks permission. |
| Order Service requests token exchange for `payments.admin` out of bounds | Authorization Server rejects; scopes never escalate. |
| User lost permission before consumer ran sensitive job | Enforces chosen revalidation/snapshot policy; never allows silently. |
| Two messages for the same operation are redelivered | Idempotency protects side effects and audit reflects duplicates. |
| Token/JWKS/introspection/PDP unavailable | Fails closed per policy; never falls back to trusting forged headers. |
| Caller calls internally bypassing Gateway | Request still checked by service AuthN/AuthZ. |

Test on **real execution paths**: Gateway, service methods, gRPC methods, background consumers, and data-access policies. Validator unit tests help yet do not prove proxies/sidecars strip forged headers, credentials carry right audiences, or every route is protected.

When using test tokens, sign with dedicated test issuers/keys and isolate environment trust; never hardcode production tokens/secrets in repositories or CI logs.

## 17. Case Study: Checkout Abused as an Over-Privileged "Acting-On-Behalf" Proxy

### Weak Design

```text
User U → POST /checkout?orderId=O-of-V → Checkout
                                           |
                                           | service key with payments:admin
                                           ▼
                                         Payment
                                           |
                                     charge order O-of-V
```

Checkout authenticates U but does not verify ownership of `orderId`. Payment sees a valid service key and executes the charge. This is a confused deputy: caller U controls input causing Checkout to wield its elevated rights to do what U cannot do.

### Improved Design

1. Checkout verifies U's access token, checkout operation scope, and valid tenant.
2. Checkout looks up the order on the backend, confirming the U–Order relationship, state, amount, and business conditions before issuing commands.
3. Calling Payment, Checkout uses a delegated token `aud=payments-api`, minimal scope `payments.charge`, subject U, and authenticated Checkout workload identity.
4. Payment verifies the token, caller, delegation, and independently validates `orderId`, amount, tenant, and business conditions against trusted records.
5. Payment applies a stable idempotency key for the payment operation, preventing retries from duplicating charges.
6. Both services audit subject U, actor Checkout, action, resource, and decision; never log bearer tokens.

```text
Client(U)
  │ user token
  ▼
Checkout
  ├── AuthN token + AuthZ owner/order/tenant
  ├── Token Exchange (subject U, audience Payment, scope charge)
  └── HTTPS/mTLS + delegated access token ──────> Payment
                                                    ├── validate issuer/audience/scope
                                                    ├── authenticate caller/workload
                                                    ├── authorize U + resource + tenant
                                                    ├── enforce idempotency
                                                    └── commit + audit
```

To prevent double charges on timeout, unknown payment outcomes must be verified via operation ID rather than starting a new transaction with a different idempotency key. This is a business correctness requirement paired with security.

## 18. Threat Model and Design Checklist

When adding an internal API, answer:

1. **Which callers can reach this API?** Public, Gateway, services, jobs, or message consumers? How is each entry path authenticated?
2. **Who are the subject and actor?** Does the call represent a user or a workload? Can the delegation trail be proved?
3. **For which audience was the token issued?** Does the service verify issuer, signature, timestamps, and audience?
4. **Which scopes/permissions are granted?** Can narrower tokens be exchanged for downstream calls instead of forwarding broad privileges?
5. **Who checks resource-level policy?** Where do owner, tenant, state, object attributes, and action permissions come from?
6. **Does the service hold broad downstream privileges?** Can callers manipulate IDs, paths, queries, amounts, or tenants to abuse those rights?
7. **Do async paths change delegation semantics?** How are expired tokens, revoked permissions, redelivery, provenance, and idempotency handled?
8. **What happens if policy cannot be evaluated?** Does it fail closed, classify errors, log safely, and bound retries?
9. **Can credentials leak into unrelated systems?** Inspect proxies, redirects, outbound HTTP clients, event payloads, baggage, and logs.
10. **Have negative attacks been tested?** Header spoofing, cross-tenant, cross-user, wrong audience, service lateral movement, direct internal calls.

Checking "authenticated" at the Gateway only partially answers questions 1 and 3. Resource permissions and intermediary service bounds remain each boundary's responsibility.

## 19. Applied Exercises

### Exercise 1 — Identify Confused Deputy

Admin Report Service holds a service account reading all invoices. Endpoint `GET /invoices/{invoiceId}` only checks that the user is logged in and queries invoices by ID. Perform the following:
- Identify which privilege is abused and which input the attacker controls.
- Propose a subject–tenant–invoice–action check.
- Specify where AuthN/AuthZ is needed: Gateway, Report Service, and data access.
- Write a test where a tenant A user requests a tenant B invoice.

### Exercise 2 — Compare Two Token Propagation Paths

Given the chain Gateway → Cart → Pricing → Payment. The client token carries `aud=public-api` and `scope=checkout.start`. Explain why forwarding that same token to Payment is wrong if Payment accepts only `aud=payments-api`; propose a token exchange chain, minimal scopes, and where to record `actor`.

### Exercise 3 — Review Trust Boundaries

A team passes `X-User-Id` and `X-Roles` from Gateway to every service because "all traffic is inside the VPC". Identify at least three privilege-bypass vectors, header strip/rewrite rules, and mechanisms for downstream services to verify callers. Explain why mTLS alone does not automatically prove user rights on a resource.

### Exercise 4 — Permissions in Message Queues

Order Service emits `OrderPaymentRequested`, processed by a Worker 30 minutes later. Design minimal payload, provenance, authorization decisions at publish and/or consume time, worker privileges, idempotency, and behavior when the user's permissions are revoked during the wait.

## 20. Takeaways

- **Always distinguish the user (subject) from the calling service (actor).** Both may need independent authorization.
- **A valid token does not equate to rights on every resource.** Audience, scope, tenant, ownership, and business state play distinct roles.
- **High-privilege intermediary services are prime confused deputy targets.** Never let callers control target resources or service privileges without verification.
- **Never trust user/role/tenant headers from clients.** Headers carry security weight only inside an authenticated, protected trust boundary.
- **Bound delegation by audience, scope, lifetime, and caller.** Token exchange is an implementation tool where IdPs support it, never an excuse to broaden access.
- **Every service protects its own operations and resources.** Gateways, mTLS, and service credentials are complementary layers, not substitutes for business authorization.
- **Capture full subject, actor, action, resource, and tenant in audits**, while keeping tokens and secrets out of logs.

Proper identity propagation means carrying **verifiable proof and bounded authority**, enabling every service to defend its own resources. When every hop authenticates callers, narrows delegated privileges, and evaluates user rights on real resources, intermediary services never become privilege-escalation paths.