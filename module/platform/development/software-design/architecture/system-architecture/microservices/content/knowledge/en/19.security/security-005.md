# Authorization at the Service Owning the Data and Behavior

## 1. Objectives

In a microservices architecture, each service should **own the responsibility for deciding and enforcing access permissions over the data and business behavior it owns**. An API Gateway, frontend, or calling service may reject some requests early, yet the resource-owning service must still enforce authorization at its own trust boundary.

One guiding question runs throughout this lesson: **Who is allowed to perform which action on which object, in which context, and which service holds enough information to decide?**

After reading, you should be able to distinguish:

- Authentication and authorization.
- API access permission (endpoint-level) versus permission on **a specific data object** (object-level).
- Read access versus permission to mutate state, execute transactions, or trigger behavior.
- The roles of the Gateway, data-owning service, application layer, domain layer, and database.
- How to apply authorization across microservice call chains, background jobs, and asynchronous events.

**Terminology note:** "Data-owning service" means the microservice responsible for business rules and lifecycle management of that data—not that an end user is the "owner" of the record in the same sense. Both concepts coexist: Order Service owns the Order aggregate, while a customer may be the party authorized to view a specific order.

## 2. Opening Example: An Ordering System

Consider a system composed of these services:

| Service | Data / Behavior Owned | Example Authorization Decision |
|---|---|---|
| Identity Service | Identities, logins, groups/tenants, identity claims | Who is the principal; is the token valid? |
| Order Service | Orders, order items, order cancellation | May Customer A view/cancel Order X? |
| Payment Service | Transactions and payment state | Should a charge/refund command be accepted? |
| Inventory Service | Stock levels, reservations/releases | Which service or staff member may adjust stock? |
| Customer Service | Customer profiles | Who may view or edit personal data? |

Customer A logs in, obtains a valid access token, and calls `GET /orders/123`. If order 123 belongs to Customer B, **a valid token is still insufficient**. Order Service must deny the request after checking the relationship between the caller and order 123 itself.

Similarly, a support agent may view an order within their assigned scope without being authorized to issue refunds. Even if the "Refund" button is hidden in the UI, a direct request to the refund endpoint must still face authorization checks inside Payment Service.

Two common security vulnerabilities to prevent:

1. **BOLA/IDOR** (Broken Object Level Authorization / Insecure Direct Object Reference): using someone else's ID to access an object without verifying permissions on that object.
2. **BFLA** (Broken Function Level Authorization): a caller accesses a function or operation that their role, relationship, or business conditions do not permit.

## 3. Why Must Checks Live in the Owning Service?

### 3.1. The Owning Service Understands the Object and Business Rules

The gateway may know a request carries a token, the token includes scope `orders.read`, and the URL starts with `/orders`. Yet the gateway typically does not know:

- Which tenant, customer, or group Order 123 belongs to.
- Whether the order is in `DRAFT`, `PAID`, or `SHIPPED` state.
- Whether the staff member is assigned to handle the order or only holds aggregate read access.
- Whether cancellation/refund requires two-step approval.
- Whether a record is masked due to compliance rules or locked for processing.

Only the service owning the aggregate and related policies holds full context for accurate decisions—or to invoke a policy service backed by authoritative data.

### 3.2. Never Assume "Internal Means Trusted"

Requests can arrive via multiple paths:

~~~text
Web app       ---> API Gateway ---> Order Service
Mobile app -----------------------> Order Service (via another ingress)
Service A ----mTLS/service token--> Order Service
Scheduled job --------------------> Order Service
Event consumer -------------------> Order Service
~~~

If authorization is checked only at one specific Gateway, other paths can bypass policy. Rules must be enforced at Order Service's trusted entry points or inside service methods reachable across multiple paths.

**Every entry point capable of triggering the same behavior must pass through the same policy.** This does not mean duplicating check code in every controller; centralize authorization logic in a shared policy/layer and ensure no path bypasses it.

### 3.3. Layered Responsibilities

| Location | Appropriate Checks | What Not to Assume |
|---|---|---|
| Client/UI | Hide controls, early feedback | UI is a security boundary |
| API Gateway | TLS, coarse token checks, rate limits, routing, broad scopes | Gateway knows per-record permissions |
| Owning service | Verified identity, tenant, actor, resource, action, context, business state | Internal requests are allowed by default |
| Domain/application layer | Invariants, command authorization, valid state transitions | Checking at the HTTP controller alone is enough |
| Data access/DB | Tenant/owner-scoped queries, RLS where appropriate | Filtering data after returning rows is enough |

Organizing principle: **Verify at the boundary; enforce policies where context lives; scope queries at the data layer.**

## 4. Authentication, Authorization, and Decision Inputs

**Authentication** answers "Who is this user or workload?". For example: an access token verified for signature, issuer, audience, and expiration; or a workload authenticated via mTLS.

**Authorization** answers "Is this principal allowed to perform this action on this resource at this time?". A policy typically takes:

~~~text
Decision = authorize(
    principal,        // user/service identity
    action,           // order.read, order.cancel, refund.approve
    resource,         // Order #123, Payment #456
    context           // tenant, organization, assignment, time, state
)
~~~

Example policy to read an order:

~~~text
ALLOW order.read if:
  actor belongs to the order's tenant
  AND actor has permission orders.read
  AND (
      actor is the customer who placed the order
      OR actor is the assigned support agent
      OR actor holds audit permission with matching scope
  )
Otherwise DENY.
~~~

Example policy to cancel an order:

~~~text
ALLOW order.cancel if:
  actor belongs to the right tenant
  AND has permission orders.cancel
  AND (is the order placer OR authorized staff)
  AND order is in a cancellable state
  AND order has not entered irreversible fulfillment.
~~~

Here, "permitted to cancel by authority" and "permitted to cancel by state" should be modeled explicitly, even if the application returns different errors for missing permissions versus invalid state. Never reveal the state of an order the caller is not permitted to know about.

## 5. Authorization Policy Models

### 5.1. RBAC — Role-Based Access Control

Permissions are assigned via roles. Example: `CUSTOMER` has `orders.read_own`; `SUPPORT` has `orders.read_assigned`; `FINANCE_APPROVER` has `refunds.approve`.

Advantages: simple, easy to manage functional groups. Limitation: role `"SUPPORT"` alone cannot decide **which specific orders** may be viewed. Creating roles for every individual relationship leads to role explosion.

### 5.2. ABAC — Attribute-Based Access Control

Decisions rely on attributes of the actor, resource, and context:

- `actor.tenantId == order.tenantId`;
- `order.region` is in the actor's managed region list;
- `order.total <= actor.approvalLimit`;
- `order.status == PENDING`;
- actor holds a session authenticated at a level matching the sensitive operation.

Advantages: fine-grained policy expression. Limitation: requires trusted attribute sources, freshness guarantees, and explainable decisions.

### 5.3. ReBAC — Relationship-Based Access Control

Permissions derive from relationships, such as "user is owner of order", "user is a member of the team handling the case", or "manager oversees the assigned group".

Fits cases where relationships and sharing change frequently. For complex relationship graphs, a dedicated policy/relationship service can be used, yet the owning service must still invoke/check results and enforce remaining business constraints.

### 5.4. Practical Combinations

Many services need **RBAC + ABAC/ReBAC**:

~~~text
CanReadOrder =
    hasPermission(actor, "orders.read")
    AND sameTenant(actor, order)
    AND (
        isOrderCustomer(actor, order)
        OR isAssignedSupport(actor, order)
        OR hasScopedAuditAccess(actor, order)
    )
~~~

Avoid a blanket `isAdmin` flag granting access to all resources unless tightly defined, scoped, audited, and approved. Privileged access still requires bounds by tenant, business domain, data type, and time.

**Deny by default, grant least privilege.** If context is insufficient to evaluate policy, fail closed safely rather than guessing allow.

## 6. Object-Level Data Authorization

### 6.1. Never Trust IDs in URLs

Dangerous handler:

~~~java
@GetMapping("/orders/{id}")
public OrderDto getOrder(@PathVariable UUID id) {
    return OrderDto.from(orderRepository.findById(id).orElseThrow());
}
~~~

This snippet can return anyone's order if a caller guesses or obtains a UUID. Hard-to-guess UUIDs **are not an authorization mechanism**. Likewise, changing an ID from 1001 to 1002 is a classic BOLA probe on sequential numeric keys.

Extract principal/tenant from a **verified identity context**, query data within the valid scope, and apply the specific policy:

~~~text
validatedIdentity = authenticationContext.requirePrincipal()
order = orderRepository.findByIdAndTenantId(
    orderId,
    validatedIdentity.tenantId
)
if order does not exist:
    return not-found (per non-disclosure policy)
authorization.requireCanRead(validatedIdentity, order)
return dataProjectionAllowedFor(validatedIdentity, order)
~~~

**Tenant IDs in client-sent headers, query strings, or request bodies must never be trusted blindly.** If an API allows switching an active tenant, verify the actor is genuinely a member or holds valid delegation for that tenant before querying.

### 6.2. Authorize Lists, Searches, and Aggregations Too

Bugs do not appear only on `GET /orders/{id}`. You must also restrict:

- `GET /orders`: returned lists include only orders within the actor's scope.
- `GET /orders/search`: filters always include tenant and permission scope.
- `GET /orders/count`: totals must not leak counts outside authorized scope.
- CSV/Excel/PDF exports: enforce identical filters; never skip policy because a job runs in the background.
- Dashboards, summary reports, autocomplete, notification previews: prevent indirect data leaks.
- GraphQL resolvers / gRPC methods: still check permissions on actual resources.

An anti-pattern is fetching all orders and filtering in the application after pagination:

~~~text
SELECT * FROM orders ORDER BY created_at DESC LIMIT 20 OFFSET 40;
filter(result, actorAllowed);
~~~

This causes sparse/short pages, leaks counts, and wastes resources. Push SQL-expressible tenant/permission predicates **into the query before `LIMIT`/`OFFSET`**, then apply remaining business policies per record as needed. If complex relationship policies cannot be pushed completely to SQL, design an explicit query/pagination strategy rather than silently returning inaccurate results.

### 6.3. Field-Level Authorization

Permission to read an Order does not grant permission to read all of its fields. Example:

| Principal | Permitted Fields | Restricted Fields |
|---|---|---|
| Ordering customer | Items, total, status, their own shipping address | Internal fraud-review notes |
| Delivery courier | Info needed for delivery | Sensitive payment details |
| Support agent | Fields needed for the assigned case | Card details, technical secrets |
| Report consumer | Aggregated or properly anonymized data | Unnecessary personal data |

Projections/DTOs are effective tools: construct responses solely from permitted fields. Never return an entire entity hoping the frontend will hide sensitive fields.

### 6.4. Tenant Isolation

In multi-tenant SaaS, tenant predicates should exist from base queries through writes:

~~~sql
SELECT id, status, amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :trusted_tenant_id;
~~~

`:trusted_tenant_id` represents a verified value, never taken directly from untrusted input. Row-level security (RLS), per-tenant schemas/databases, or DB access restrictions can be added as defense in depth. RLS does not replace operation permissions, user relationships, or business state checks inside the service.

## 7. Authorizing Behavior: Commands and State Transitions

Read permission usually differs from state-mutation permission. A user may view an order without being allowed to cancel it; a staff member may propose a refund without being allowed to approve it themselves.

Example actions in Order Service:

| Action | Typical Authorization Condition | Business Invariant |
|---|---|---|
| `order.read` | Same tenant, is customer/assigned staff | Resource exists |
| `order.cancel` | Customer or authorized staff | State is pre-shipment and cancellable |
| `order.changeAddress` | Customer or authorized support | Shipping label not finalized |
| `order.approveDiscount` | User with sufficient approval limit | Discount rate and workflow valid |
| `order.export` | Export permission and record scope | Sensitive fields filtered, volume bounded |

Enforce checks in the service method of the **actual command**, not solely at the UI or controller:

~~~text
request -> authenticate actor
        -> locate aggregate in tenant scope
        -> authorize action for actor + aggregate
        -> validate domain state/invariants
        -> execute transition in transaction
        -> emit event / audit
~~~

Never equate "actor has role SUPPORT" with "actor may run every Order Service action". Actions should have distinct permission codes and policies, such as `orders.read`, `orders.cancel`, and `orders.address.update`.

### 7.1. When to Check Permissions and State?

Authorization depending on resource state can change between read and write. For sensitive commands, perform object lookup, authorization, and update inside an appropriate transaction; use optimistic locking (version) or row locks when needed to prevent race conditions.

For example, two actors concurrently try to approve and cancel the same order. If both read `PENDING` state and update without concurrency control, business invariants can be bypassed. Authorization does not replace transactional consistency rules.

### 7.2. Privileged Actions and Two-Person Approval

For large refunds, admin permission changes, or bulk exports, you may need:

- Separate execution permissions and approval permissions.
- Creators cannot approve their own requests (separation of duties).
- Bounds on value, region, tenant, or time window.
- Step-up authentication or re-approval for sensitive actions.
- Audit records tracing who requested, who approved, and which decision applied.

These rules belong to the behavior-owning service's policy, even when the approval screen lives in a shared admin portal.

## 8. Enforcement Architecture: PEP, PDP, and Attribute Sources

An authorization check can be modeled with three components:

- **PEP (Policy Enforcement Point):** blocks requests/commands if denied, usually in the owning service's application layer.
- **PDP (Policy Decision Point):** function or service producing allow/deny decisions from policy.
- **PIP (Policy Information Point):** retrieves required attributes such as roles, relationships, tenant, resource properties, and policy version.

Reference flow:

~~~text
                        +---------------------+
Client -> Gateway ----> | Order Service       |
  preliminary token chk |   PEP               |
                        |   |                 |
                        |   v                 |
                        |   PDP / Policy      |
                        |    ^       ^        |
                        |    |       |        |
                        | resource  actor     |
                        |    |       |        |
                        | Repository / PIP    |
                        |   |                 |
                        |   v                 |
                        |  Domain command     |
                        +---|-----------------+
                            v
                          Database
~~~

The PDP may be plain code inside the service, an embedded policy engine, or a centralized authorization service. Deployment choices depend on complexity, latency, consistency requirements, and policy sharing across services.

**Centralizing policy definitions does not mean omitting enforcement.** The owning service still needs a PEP blocking every entry point so no path executes commands without applying a decision.

If the PDP fails to respond, design risk-appropriate fail-closed behavior rather than implicitly allowing. Explicitly defined public/safe operations may have dedicated policies, never turning a PDP outage into default access.

## 9. Trusted Identity and Context

### 9.1. Verify Access Tokens for the Right Recipient

A service receiving a JWT must not merely decode the payload and trust its claims. Verify signature, allowed algorithms, issuer, expiration, expected audience, and relevant deployment conditions. Token permissions/scopes must be interpreted under the issuer–receiver contract.

Illustrative payload example:

~~~json
{
  "iss": "https://identity.example.internal/",
  "sub": "user-42",
  "aud": "orders-api",
  "exp": 1890000000,
  "tenant_id": "tenant-blue",
  "scope": "orders.read orders.cancel"
}
~~~

Read `tenant_id` or `scope` only after the token is verified and the service trusts the issuer for those claims. **A scope like `orders.read` does not say `user-42` has rights on `order-123`**: combine it with object-level checks.

### 9.2. Never Trust Self-Asserted Identity Fields

Headers like `X-User-Id`, `X-Tenant-Id`, `X-Role`, or a JSON `userId` field do not prove identity on their own. When using a trusted-gateway model, ensure the backend cannot be reached directly bypassing the gateway, client-sent headers are stripped/overwritten, and the internal channel is authenticated. More commonly, services verify an appropriate access token directly or use internal tokens issued under an explicit trust mechanism.

### 9.3. Memberships and Permissions Can Change

A non-expired JWT does not reflect the latest permission state in the database. If a user was just removed from a tenant or a staff member just lost approval rights, an existing token may still hold older claims. Depending on sensitivity:

- Short-lived access tokens paired with appropriate session revocation.
- Re-checking membership or delegation status against the source of truth for sensitive actions.
- Policy/membership version stamps to detect stale caches.
- Token introspection or revocation lists if architecture and latency budgets permit.
- Explicit TTLs and invalidation strategies for decision caches.

Never assume all permission data synchronizes instantaneously across systems; document acceptable staleness windows and emergency revocation procedures.

## 10. Java / Spring Boot Example: Checking at the Owning Service

The example below illustrates Order Service's structure. Some domain/repository classes and methods are abbreviated to focus on the authorization flow.

### 10.1. Extracting the Actor from Verified Context

~~~java
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

public record Actor(
        String subjectId,
        String tenantId,
        Set<String> authorities
) {
    public boolean hasScope(String scope) {
        return authorities.contains("SCOPE_" + scope);
    }
}

@Component
class ActorFactory {
    public Actor from(Authentication authentication) {
        if (!(authentication instanceof JwtAuthenticationToken token)
                || !authentication.isAuthenticated()) {
            throw new org.springframework.security.access.AccessDeniedException(
                    "Authenticated JWT required");
        }

        String subject = token.getToken().getSubject();
        String tenant = token.getToken().getClaimAsString("tenant_id");
        if (subject == null || tenant == null || tenant.isBlank()) {
            throw new org.springframework.security.access.AccessDeniedException(
                    "Missing trusted identity context");
        }

        Set<String> authorities = authentication.getAuthorities()
                .stream()
                .map(GrantedAuthority::getAuthority)
                .collect(Collectors.toUnmodifiableSet());

        return new Actor(subject, tenant, authorities);
    }
}
~~~

Assumptions: the security layer already authenticated the token, verified audience for `orders-api`, and mapped scopes to `SCOPE_` authorities. If users may belong to multiple tenants, resolve the active tenant against **permitted** memberships rather than trusting an arbitrary client selection.

### 10.2. Securing the Entry Filter Chain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class ApiSecurity {
    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated());

        http.oauth2ResourceServer(oauth -> oauth.jwt(withDefaults()));
        return http.build();
    }
}
~~~

Environment-specific JWT decoder/issuer settings and **audience validation** must be added in a real application; this snippet does not configure all of those properties. Here the Gateway/service filter ensures requests hold valid identity. Object and command permissions still belong to Order Application Service.

### 10.3. Repositories Always Scope by Tenant

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<Order, UUID> {
    Optional<Order> findByIdAndTenantId(UUID id, String tenantId);
}
~~~

List queries, updates by ID, deletes, exports, and bulk actions require matching scoping. For direct JPQL/SQL updates without loading entities, include tenant predicates, required policy checks, and affected-row count verification.

### 10.4. Policy Evaluating Specific Permissions

~~~java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;

@Component
class OrderPolicy {
    void requireRead(Actor actor, Order order) {
        boolean sameTenant = actor.tenantId()
                .equals(order.getTenantId());
        boolean related = actor.subjectId()
                .equals(order.getCustomerId())
                || order.getAssignedSupportIds()
                        .contains(actor.subjectId());

        if (!sameTenant || !actor.hasScope("orders.read") || !related) {
            throw new AccessDeniedException("Order read denied");
        }
    }

    void requireCancel(Actor actor, Order order) {
        boolean sameTenant = actor.tenantId()
                .equals(order.getTenantId());
        boolean customer = actor.subjectId()
                .equals(order.getCustomerId());

        if (!sameTenant || !customer
                || !actor.hasScope("orders.cancel")) {
            throw new AccessDeniedException("Order cancel denied");
        }
    }
}
~~~

This policy illustrates a simple rule: the buyer may cancel, while assigned support may only read. Real systems may add scoped privileged roles, delegation, and business constraints. Never let a bare `"SUPPORT"` string grant access to all orders.

### 10.5. Checking Permissions During Business Execution

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.security.access.AccessDeniedException;

@Service
public class OrderApplicationService {
    private final OrderRepository repository;
    private final OrderPolicy policy;

    public OrderApplicationService(
            OrderRepository repository,
            OrderPolicy policy
    ) {
        this.repository = repository;
        this.policy = policy;
    }

    @Transactional(readOnly = true)
    public OrderView getOrder(UUID orderId, Actor actor) {
        if (!actor.hasScope("orders.read")) {
            throw new AccessDeniedException("Missing read permission");
        }

        Order order = repository.findByIdAndTenantId(
                orderId, actor.tenantId()
        ).orElseThrow(OrderNotFoundException::new);

        policy.requireRead(actor, order);
        return OrderView.from(order);
    }

    @Transactional
    public void cancelOrder(UUID orderId, Actor actor) {
        if (!actor.hasScope("orders.cancel")) {
            throw new AccessDeniedException("Missing cancel permission");
        }

        Order order = repository.findByIdAndTenantId(
                orderId, actor.tenantId()
        ).orElseThrow(OrderNotFoundException::new);

        policy.requireCancel(actor, order);
        order.cancelBy(actor.subjectId());
        // Domain guarantees state allows cancellation;
        // use optimistic locking / locking as needed.
    }
}
~~~

`Order`, `OrderView`, `OrderNotFoundException`, and `cancelBy` are domain types/methods to define. The service must map errors per API contract and set appropriate transactions/locking. The key point is that **authorization decisions occur inside the application service near the owned aggregate**, ensuring other legitimate callers traverse the exact same logic.

The controller acts strictly as an adapter:

~~~java
import java.util.UUID;
import org.springframework.security.core.Authentication;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderApplicationService orders;
    private final ActorFactory actors;

    OrderController(OrderApplicationService orders, ActorFactory actors) {
        this.orders = orders;
        this.actors = actors;
    }

    @GetMapping("/{id}")
    OrderView get(@PathVariable UUID id, Authentication authentication) {
        return orders.getOrder(id, actors.from(authentication));
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancel(
            @PathVariable UUID id,
            Authentication authentication
    ) {
        orders.cancelOrder(id, actors.from(authentication));
        return ResponseEntity.noContent().build();
    }
}
~~~

Using `@PreAuthorize` or filters for coarse permissions is appropriate, yet **does not replace** relationship and state checks on the actual resource. If an annotation policy already queries a record separately, account for double-query cost and state drift before writes; integrating policy checks directly into the application service loads data and validates within one transaction.

## 11. Service-to-Service Calls: Avoid Vague Trust-Based Authorization

### 11.1. Workload Identity Differs from User Identity

Suppose Order Service calls Payment Service to request a refund. At least two entities matter:

- **Calling workload:** Order Service, authenticated via service credentials, mTLS, or a token whose audience is Payment Service.
- **Initiator:** `user-42` or an automated process; this context must be verified/delegated if refund policy depends on the user.

Payment Service must not interpret "request came from Order Service" as blanket authority to refund anything. It must verify the service caller may invoke that action, the payload references a valid order/payment, the amount matches, transaction state permits it, and approval rules are met.

### 11.2. Avoiding Confused Deputy

**Confused deputy** occurs when a high-privilege service performs an action on behalf of a low-privilege caller without checking delegated scope.

Bad example:

~~~text
User X lacks refund permission
  -> calls Order Service /orders/123/refund
  -> Order Service uses high-privilege service token
  -> Payment Service refunds because it only trusts the service token
~~~

Safer flow:

~~~text
User X -> Order Service
  1. Authenticate user
  2. Check refund permission on order 123
  3. Build business command bound to order, payment, amount
  4. Call Payment Service using proper credential/delegation
Payment Service:
  5. Authenticate workload and scope/audience
  6. Verify command authority, references, limits, and payment state
  7. Execute idempotent transaction, audit result
~~~

Use token exchange/delegated tokens with narrow scopes, specific audience, and short lifetimes, or internal commands with integrity and verification policies. Never invent an `X-Acting-As` header and trust it as proof of delegation.

### 11.3. Who Decides When Permissions Span Two Domains?

For instance, cancelling an order affects both payment and shipping. Order Service decides whether the actor may **request order cancellation**. Payment Service decides whether a **refund** may execute on the matching Payment. Shipping Service checks whether the **shipment can be cancelled** in its current state.

Each service protects **its own resources and behavior**. An orchestration/saga can coordinate steps, yet must never override the policies and invariants of participating services.

## 12. Background Jobs, Messages, and Event-Driven Authorization

An HTTP request can become a job or event processed minutes later. The initiator's permissions may have changed while waiting.

Distinguish two job classes:

1. **System-initiated:** scheduled jobs closing expired orders, reconciling, or running periodic billing; execute under dedicated system workload identities and permissions.
2. **User-initiated:** data exports, refunds, or bulk actions requested by a user; record requester identity, tenant, approved scope, and re-check permissions at execution time as required.

Never embed a raw user access token in a queue message to use hours later. The token may expire, carry the wrong audience, and leak via brokers/logs. Instead, design **scoped authorization grants or job credentials** with appropriate policy revalidation.

An event like `OrderCreated` is evidence of a fact per inter-service contract, **not a blanket pass** for consumers to read full customer profiles or invoke arbitrary commands. Consumers remain restricted to reading/writing resources allowed by their own roles and contracts.

If a job was approved at creation yet runs after the user loses access, the business must define explicitly: honor the approval snapshot taken at enqueue time, or re-validate and abort the job. That choice depends on action risk; avoid one-size-fits-all assumptions across reports, payments, and security operations.

## 13. Where Should Policies Live and How to Keep Them Consistent?

### 13.1. Source of Truth by Data Type

| Attribute / Decision | Common Source of Truth |
|---|---|
| Identity and tokens | Identity provider / authorization server |
| Tenant membership | Identity/organization system managing memberships |
| Order owner, assignee, state | Order Service |
| Refund/payment state | Payment Service |
| Shared group/assignment graphs | Organization/relationship service or policy store |
| Approval limit rules | Domain service or governed policy engine |
| Allow/deny decision | PDP per policy, PEP in the executing service |

Avoid replicating every attribute into the Gateway and relying on stale copies for sensitive writes. If caching is needed for latency, publish maximum staleness bounds and invalidation rules.

### 13.2. Local Policy vs. Central Policy Engine

**Local policy:** easy access to domain data within the same transaction, low latency, no network dependency at decision time. Trade-off: managing rule duplication across services.

**Central policy engine:** easier governance of shared rules and policy version tracing, well suited to complex permission graphs. Trade-off: services must supply full context, handle timeouts/consistency, and still enforce domain invariants/transactions.

Hybrid approaches work well: shared org rules in a central PDP; specific relationships and business state in the owning service. Regardless of whether decisions are central or local, the service mutating data must enforce the outcome.

### 13.3. Time-of-Check / Time-of-Use (TOCTOU)

Dangerous scenario: check permission on an Order while `PENDING`, wait seconds, then write after the Order became `SHIPPED`. Counter with proper transactions, version checks, conditional updates, or locking; in distributed systems lacking shared transactions, use precondition-guarded commands and handle conflicts explicitly.

Authorization is a **decision at time of use**; cached prior permissions or earlier passing checks do not guarantee the current mutation remains valid.

## 14. Returning Errors Without Leaking Data

Choose HTTP behavior per API contract:

| Situation | Common Response | Notes |
|---|---|---|
| Missing/invalid credentials | 401 | Do not leak token validation internals |
| Authenticated but lacking action permission | 403 | Do not return sensitive resource fields |
| Resource missing or existence must be hidden | 404 | Consistent 404 can mitigate enumeration |
| Permitted, but state conflicts | 409 | Return state details only if actor may know them |
| Policy engine/attribute source fails | 503/5xx or defined domain error | Never turn errors into allow |
| Rate limited | 429 | Rate-limit policy independent of authorization |

For instance, if user A guesses B's order ID, a design may return 404 for both "does not exist" and "exists in another tenant". Yet do not change only the status code: message body, response timing, counts, and secondary endpoints must also avoid accidentally confirming resource existence.

User-facing error messages should stay concise; server logs can capture internal decision codes for investigation without storing tokens or sensitive payloads.

## 15. Auditing, Metrics, and Operations

For high-impact actions, emit structured, traceable audit records:

~~~json
{
  "time": "2026-11-12T02:00:00Z",
  "actorType": "USER",
  "actorId": "user-42",
  "callingService": "order-api",
  "tenantId": "tenant-blue",
  "resourceType": "ORDER",
  "resourceId": "order-123",
  "action": "order.cancel",
  "decision": "DENY",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "policyVersion": "orders-policy-v7",
  "traceId": "trace-example"
}
~~~

This is an illustrative schema, not real data. For personal data or financial actions, enforce appropriate storage security, access controls, and retention periods; never log access tokens, secrets, PAN/card details, or full request bodies.

Track metrics such as denials per action/tenant, PDP errors, authorization latency, cache hit/stale rates, cross-tenant rejections, and anomalous access patterns. Alerts should distinguish misconfigurations blocking legitimate users en masse from ID-enumeration scans.

Policy changes should have versioning, reviewers, changelogs, impact testing, and rollback mechanisms. A bug in a centralized policy can affect many services, so roll out high-risk changes in stages.

## 16. Mandatory Functional and Security Test Scenarios

| Scenario | Expected Outcome |
|---|---|
| Missing token | Protected endpoint cannot be accessed |
| Wrong issuer/audience or expired token | Rejected before entering business logic |
| User in right tenant, right owner, right permission | Allowed to read/execute valid action |
| User in right tenant but different person | Denied unless relationship/delegation exists |
| User in tenant A supplies resource ID of tenant B | No data returned, no unnecessary existence confirmation |
| User has `orders.read` but lacks `orders.cancel` | Can read, cannot cancel |
| User has `orders.cancel` but Order is `SHIPPED` | Cannot cancel, invariant preserved |
| Support agent not assigned to case | Cannot view/modify out-of-scope data |
| Assigned support has read-only rights | Cannot refund/cancel unless policy permits |
| List/search/export | Returns only records and fields within authorized scope |
| Bulk update containing IDs across tenants | Every ID checked; unauthorized items never skipped |
| Direct service call bypassing frontend/Gateway | Still requires authentication and authorization |
| Service A calls Payment Service using workload token | Bounded to exact scope, action, and resource |
| Missing policy attributes / temporary PDP failure | Never defaults to allow |
| Membership or permission recently revoked | Behaves per published consistency/TTL policy |
| Concurrent state-mutating operations | Cannot bypass transactional/invariant guards |
| Delayed event/job execution | Follows execution-time authorization mechanism |
| Permission cache with wrong tenant/actor key | Never shares decisions across non-equivalent principals |

### Testing Beyond HTTP

Unit-test policies over `(actor, resource, action)` matrices; integration-test through repositories; test application services directly; test every entry point such as jobs, consumers, and gRPC; run concurrency tests to catch races. Property-based testing can assert invariants such as "no actor in tenant A can read tenant B data" across broad input combinations.

Specifically for pagination and exports, thoroughly test `count`/`sort`/`filter` combinations to verify authorization filters apply **before data leaves the service**.

## 17. Common Design Mistakes

1. **Checking permissions only in the frontend:** users can call APIs directly.
2. **Relying solely on the Gateway:** alternate entry points or internal calls can bypass it.
3. **Believing a valid JWT grants access to every record:** leads directly to BOLA.
4. **Using hard-to-guess UUIDs instead of authorization:** IDs leak via URLs, logs, or other channels.
5. **Trusting `tenantId`/`userId` from the request:** creates cross-tenant access risks.
6. **Guarding controllers while skipping service methods/jobs/consumers:** business actions have other paths.
7. **Over-privileging service accounts:** creates confused deputies.
8. **Fetching lists then filtering in UI or after pagination:** leaks data and breaks results.
9. **Omitting field-level policies:** returns entities exposing unneeded sensitive fields.
10. **Using overly stale policy caches:** permission revocations miss SLAs.
11. **Checking permissions separately from state updates:** race conditions expose or corrupt data.
12. **Using unscoped `"admin"` privileges:** hard to audit and widens blast radius.
13. **Allowing requests when the policy engine fails:** fail-open introduces severe risk.
14. **Not auditing sensitive decisions:** hinders investigation of privilege abuse and anomalous changes.

## 18. Policy Design Process for a New API

Example requirement: "Add `POST /orders/{id}/cancel`."

**Step 1 — Identify the owner.** Order Service owns Orders and cancellation behavior; side effects on Payment/Shipping must be coordinated via their respective service contracts.

**Step 2 — Define actor/action/resource.** Actors may be customer or support; action is `order.cancel`; resource is the Order identified by `id`.

**Step 3 — List allow conditions.** Right tenant, `cancel` permission, actor is placer/authorized staff, cancellable state, approval rules satisfied.

**Step 4 — Identify required attributes.** Tenant, customer, assignee, status, version from Order Service; membership/delegation from trusted sources.

**Step 5 — Place PEP and transaction boundaries.** Controller authenticates and normalizes request; application service loads aggregate within tenant scope, enforces policy, executes domain cancel inside appropriate transaction/locking.

**Step 6 — Define failure semantics.** Missing identity: 401; missing permission: 403 or 404 per policy; invalid state: contract conflict error; policy-source failure: fail closed.

**Step 7 — Protect downstream calls.** Order Service sends context-bound commands to Payment/Shipping; those services authenticate the workload and enforce their own checks.

**Step 8 — Audit and test.** Safely log trace/actor/action/decision; test cross-tenant, wrong owner, missing role, changed state, direct service call, jobs, and concurrent requests.

## 19. Applied Exercise

Suppose a document-management SaaS has Document Service and Sharing Service:

- Alice owns document D1 in tenant T1.
- Bob is in the same tenant but has not been shared D1.
- Carol belongs to tenant T2.
- Dan is an admin of tenant T1 without permission to read sensitive documents.
- A thumbnail worker may read minimal content to generate preview images.

Design policies for `document.read`, `document.share`, `document.delete`, and `document.thumbnail.generate`:

1. Which minimal claims must the actor carry? Which claims must be verified at the source?
2. Where are owner, sharee, tenant, and sensitivity classifications stored?
3. Which service decides whether Bob may view D1 after Alice shares it?
4. Why does Dan not automatically have permission to read every document?
5. How is the thumbnail worker delegated access so it cannot read arbitrary documents?
6. If Alice revokes Bob's access right after Bob queues an export, how should it be handled?
7. How do list/count/search/export queries guarantee D1 never leaks to Carol?

A good design yields explainable allow/deny decisions and enforces the same policy across HTTP, jobs, messages, and inter-service calls.

## 20. Production Readiness Checklist

- [ ] Owning service identified for every aggregate, API, and command.
- [ ] Every service entry point enforces authentication appropriate for users or workloads.
- [ ] JWTs or credentials verify issuer, audience, lifetime, and trusted sources.
- [ ] Action permissions are never equated with permissions on specific objects.
- [ ] Policies cover tenant, owner, relationships, roles, attributes, and business state.
- [ ] Detail, list, count, export, bulk, and field-projection queries are all authorization-scoped.
- [ ] Commands check permissions and invariants within an appropriate transaction boundary.
- [ ] Service accounts/delegation use narrow scopes, preventing confused deputies.
- [ ] Request headers or client-supplied IDs are never used as authorization proof.
- [ ] Policies fail closed; caching, revocation, and PDP failure strategies are defined.
- [ ] 401/403/404/409 responses never leak unauthorized data.
- [ ] Audits, metrics, and tests cover cross-tenant, roles, object-level, and race conditions.
- [ ] Jobs, consumers, and async flows carry explicit identities/permissions.
- [ ] Policy changes are versioned, reviewed, and rolled out under control.

## 21. Key Takeaways

**Whichever service owns the data and behavior must retain final authority over reading, modifying, and triggering that behavior.** The gateway filters requests and performs initial auth; clients shape UX; databases enforce low-level bounds. Yet no other layer replaces resource-bound policies and business rules in the owning service.

Mental model to remember:

~~~text
A request with a valid token
    DOES NOT imply
permission on a specific resource.

Permission to access a resource
    DOES NOT imply
permission to perform every action on it.

Being trusted on an internal call
    DOES NOT imply
authority to act arbitrarily on someone else's behalf.
~~~

Proper authorization must answer **who — does what — on which object — in which scope — at what time**, and enforce that answer consistently across every entry point into the service.