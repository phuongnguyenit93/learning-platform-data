# User Authentication, Authorization, and Domain-Driven Permission Decisions

A use case should only execute when the system knows **who is requesting the action** and **whether that subject is permitted to perform the action on the specific resource in the current context**. These two questions are related yet distinct. Authentication establishes the identity of the accessing subject. Authorization decides whether that subject has the right to perform a specific action.

In Domain-Driven Design (DDD), authorization is not just checking a role in a controller. Permission decisions can depend on domain context: whether an approver belongs to the same department as the request, whether a document belongs to the user's tenant, whether an expense exceeds a limit, whether an order is in a state that permits cancellation, or whether the user has a managerial relationship with the resource owner. These rules must be placed in the right layers to both secure the system and keep the domain model clear.

This lesson presents how to combine authentication, authorization, and domain-driven permission decisions in a use case; distinguishes RBAC, ABAC, and relationship-based access control; organizes policies, application services, and aggregates; and covers multi-tenancy, time-varying permissions, asynchronous tasks, auditing, and testing.

In `DOMAIN_DRIVEN_DESIGN`, a use case coordinates an actor's action through Aggregates, Repositories, and domain services. Authentication supplies a trusted identity; authorization verifies access rights; the domain model protects the business rules that must always hold true when the action is executed.

## 1. Authentication and Authorization Answer Two Different Questions

### 1.1. Authentication: Who Is Accessing?

Authentication verifies a subject's identity through appropriate credentials or proof, such as a password, passkey, certificate, token, or federated login. The outcome is typically a principal or security context containing the subject identifier and verified attributes.

For example, after successful authentication, the application might receive:

```text
subjectId = user-4821
issuer = https://identity.example
authenticatedAt = 2026-11-18T08:30:00Z
authenticationMethod = passkey
tenantId = tenant-17
```

These fields are illustrative. The application must verify signatures, issuer, audience, expiration, and credential/token conditions according to the protocol in use. Never trust a `userId` sent by the client in a request body simply because it is formatted properly.

### 1.2. Authorization: What Can the Subject Do?

Authorization evaluates an access request based on the subject, action, resource, and context:

```text
Subject:  user-4821
Action:   approve
Resource: expense-902
Context:  tenant-17, department=finance, amount=80,000,000 VND
Decision: DENY
Reason:   exceeds subject's approval limit
```

A user may log in successfully yet not be allowed to view someone else's records. Even a user with the `Manager` role is not automatically permitted to approve every request; they might only be allowed to approve requests within their own department and below a certain threshold.

### 1.3. Do Not Equate Identity, Role, and Permission

| Concept | Meaning | Example |
|---|---|---|
| Identity / Subject | Verified actor identity | `UserId(4821)` |
| Role | Assigned group of responsibilities or position | `DepartmentManager` |
| Permission | Action allowed within a scope | `expense:approve` |
| Resource | Target object being accessed | `ExpenseId(902)` |
| Policy | Rule evaluating access | Manager of same department, within limit |
| Decision | Outcome for a specific request | `ALLOW` or `DENY` |

Roles are often inputs used to derive permissions, yet roles alone are not always sufficient to make the final decision. A policy may need to inspect resource state, organizational relationships, tenant, time, or business values.

## 2. Modeling an Authorization Request

### 2.1. Four Core Components

An authorization request usually has four components:

1. **Subject:** who or what component is requesting the action?
2. **Action:** what does the subject want to do?
3. **Resource:** on which object is the action performed?
4. **Context:** what facts influence the decision?

Example in an expense management system:

```text
Subject:  employee-31
Action:   approve-expense
Resource: expense-902
Context:
  tenant: company-a
  department: sales
  amount: 12,500,000 VND
  status: SUBMITTED
  currentTime: 2026-11-18T08:45:00Z
```

If a policy receives only a role string, it may miss decisive facts like department, amount, or status. Define the minimal required context and obtain it from trusted sources.

### 2.2. Subject Must Come from a Trusted Source

The subject is normally taken from the authenticated security context. An application service should not trust `requestedBy`, `ownerId`, or `tenantId` sent by the client if those values can be derived from the login session.

Clients can send the ID of the target resource, such as `expenseId`. The server must load the resource and determine its tenant, owner, status, and necessary attributes from trusted sources. Never let clients self-declare that a document belongs to their tenant or that they are the requester's manager.

### 2.3. Action Must Express Specific Intent

Do not check only a generic permission like `hasAccess`. Identify actions with sufficient specificity:

- `expense.view`
- `expense.submit`
- `expense.approve`
- `expense.reject`
- `document.download`
- `customer.contact.update`

View permission does not automatically imply edit or delete permission. Permission to perform an action can also vary by resource type or state.

### 2.4. Context Must Be Bounded and Verified

Context can include tenant, department, data classification level, time, business location, resource status, or workflow outcome. Each attribute needs a clear data source and trust level.

Do not pass an entire raw request, token, or object graph into a policy engine. Create a strongly typed authorization context containing only the data required for the decision. This improves testability, auditing, and data control.

## 3. RBAC, ABAC, and Relationship-Based Authorization

### 3.1. Role-Based Access Control (RBAC)

RBAC assigns users to roles, then assigns permissions to roles. For example:

```text
User: linh
  -> Role: FinanceApprover
       -> Permission: expense.view
       -> Permission: expense.approve
```

RBAC is easy to understand and fits well when rights depend mainly on job function or position. However, roles alone often cannot answer questions like "can they approve their own request?", "can they approve within a spending limit?", or "can they view another tenant's documents?".

Additional conditions can be layered into a policy:

```text
FinanceApprover
AND subject.department == expense.department
AND subject.id != expense.requesterId
AND expense.amount <= subject.approvalLimit
```

### 3.2. Attribute-Based Access Control (ABAC)

ABAC incorporates attributes of the subject, resource, action, and environment into the decision. For example:

- Subject: department, employmentStatus, clearanceLevel.
- Resource: ownerId, tenantId, classification, amount, status.
- Action: view, approve, export.
- Environment: timestamp, device, session risk level.

An ABAC policy might state: employees can only view records within their tenant whose classification does not exceed their granted clearance level.

ABAC is flexible, though policies can become hard to understand if there are too many attributes, unclear data sources, or conditions duplicated across multiple places. Name policies after their business purpose, version them, and test key combinations.

### 3.3. Relationship-Based Access Control (ReBAC)

ReBAC evaluates permissions based on relationships between the subject and the resource:

- Document creator.
- Account owner.
- Member of the team managing the project.
- Direct manager of an employee.
- User with whom access has been shared.

For instance, a user can view a document if they are the owner, belong to the owning team, or have been granted view access. Relationships can be stored in the domain model, an organizational directory, or a dedicated relationship store.

### 3.4. Combining Models

Real-world systems often combine RBAC, ABAC, and ReBAC:

```text
ALLOW if:
  subject has permission "document.view"
  AND resource.tenantId == subject.activeTenantId
  AND (
       subject is owner
       OR subject belongs to shared team
       OR subject has appropriate clearance
  )
```

You do not need to pick a single model for every use case. Choose the simplest representation that accurately expresses the rules, and split policies as complexity genuinely grows.

## 4. Distinguishing Access Rights from Domain Invariants

### 4.1. Authorization Answers "Who May Request?"

Authorization verifies whether a subject has permission to request an action on a resource in the current context. For example, an employee has the `expense.approve` permission and is the manager of the department owning the request.

### 4.2. Domain Invariants Answer "Is the Action Valid Right Now?"

An Aggregate protects business conditions that must always hold true. For example:

- Cannot approve a request that has already been rejected.
- Cannot approve a request that has not yet been submitted.
- A requester cannot self-approve their own request.
- A request can only be approved once.

Some rules resemble authorization yet are actually domain invariants. For example, "a requester cannot self-approve" is a separation-of-duties rule in the approval process that may need to be enforced by the Aggregate even if the caller holds a manager role.

### 4.3. Two Complementary Layers of Checks

A use case may pass through two layers:

1. The Application layer identifies the subject and checks access permissions.
2. The Aggregate checks status and domain invariants before mutating state.

If checked only in the controller, other callers such as scheduled jobs, message consumers, or internal APIs can bypass the checks. If checked only in the Aggregate, the model may lack awareness of security system policies regarding identity, sessions, tenants, or permissions.

Do not stuff the entire security framework or JWT parsing into entities. Pass only the domain facts required for the behavior, and keep credential verification at the system edge.

## 5. Placing Responsibilities in DDD Architecture

### 5.1. Authentication at the Application/Infrastructure Edge

Web filters, middleware, or adapters verify credentials and build a principal. The application service receives an already authenticated actor rather than decoding tokens or verifying passwords itself.

```text
HTTP Request
    |
    v
Authentication Middleware
    |
    v
Authenticated Principal
    |
    v
Application Use Case
```

The application layer should receive the verified identity via a stable abstraction such as `ActorContext`, decoupled from specific web framework structures.

### 5.2. Authorization at the Application Boundary

The application service coordinates permission checks before invoking mutating behavior:

```text
ActorContext
    |
    v
Authorization Policy
    |
    v
Load Aggregate
    |
    v
Domain behavior / invariant
    |
    v
Repository save
```

The order of loading the resource and checking the policy may vary depending on whether the policy needs resource attributes. If the resource must be loaded first, ensure reading it causes no side effects and leaks no sensitive information upon denial.

### 5.3. Domain Policies for Business Decisions

Some decisions are not merely technical access permissions, but business policies. For example, approval limits depending on rank, expense category, and business unit can be modeled with a domain policy:

```java
public interface ExpenseApprovalPolicy {
    ApprovalEligibility evaluate(
        ApproverProfile approver,
        Expense expense
    );
}
```

This policy uses domain types and expresses approval rules. It needs no knowledge of JWTs, HTTP headers, or framework role strings.

### 5.4. The Aggregate Remains the Guardian of Invariants

The application service can invoke the policy and then ask the Aggregate to perform the behavior:

```java
public void approveExpense(ApproveExpenseCommand command) {
    UserActor actor = actorProvider.currentUser();
    Expense expense = expenseRepository.getRequired(command.expenseId());
    ApproverProfile profile = approverDirectory.load(actor.userId());

    authorization.requireAllowed(
        actor,
        Action.APPROVE_EXPENSE,
        ResourceRef.expense(expense.id())
    );

    ApprovalEligibility eligibility = approvalPolicy.evaluate(profile, expense);
    if (!eligibility.allowed()) {
        throw new ApprovalNotAllowed(eligibility.reason());
    }

    expense.approve(actor.userId(), command.comment(), clock.instant());
    expenseRepository.save(expense);
}
```

This is a general illustration. `authorization` can verify coarse-grained permissions, tenant, and access relationships; `approvalPolicy` checks business conditions; `expense.approve` still verifies the Aggregate's state and invariants. In an alternative design, the policy could be evaluated right before domain behavior or part of the decision passed into the Aggregate. Choose placement so rules cannot be bypassed by other write paths.

## 6. Designing Data Types for Actor and Decision

### 6.1. An Actor Is Not Always a User

An action can be performed by:

- A logged-in user.
- A machine service or workload identity.
- A scheduled job.
- A message consumer.
- An administrator assisting another user.
- A delegated process.

Do not force everything into a `UserId`. Model the subject with its kind and identifier:

```java
public sealed interface Actor
    permits UserActor, ServiceActor, SystemActor {
}

public record UserActor(UserId userId, TenantId activeTenantId) implements Actor {}

public record ServiceActor(ServiceId serviceId) implements Actor {}

public record SystemActor(String jobName) implements Actor {}
```

These types are illustrative. A system may also need tenant, issuer, or delegated actor details, while avoiding putting credentials or secrets into the domain model.

### 6.2. Decisions Should Have Explicit Semantics

Instead of returning an unexplained boolean, a policy can return a decision type:

```java
public sealed interface AccessDecision {
    record Allowed(String policyId) implements AccessDecision {}

    record Denied(String reasonCode) implements AccessDecision {}

    record Indeterminate(String reasonCode) implements AccessDecision {}
}
```

`Indeterminate` is useful when a policy cannot evaluate because a dependency is unavailable or required data is missing. At the enforcement point, the system must typically fail closed: if permission cannot be proven, do not execute the action. Still, distinguish system failures from business rejections for proper logging, retries, and presentation.

### 6.3. Do Not Let Callers Decide Permissions via Boolean Parameters

An API like `approve(expenseId, true)` is dangerous because a boolean does not indicate who decided or based on which policy. A caller could simply pass `true`.

Keep authorization decisions in a trusted component and pass only necessary domain facts into the Aggregate, or invoke root behavior after the application service verifies access. If the Aggregate needs proof of a domain condition, use a semantic type such as `ApprovalEligibility` instead of a generic boolean.

## 7. Multi-Tenancy and Data Scope

### 7.1. Tenant Is Part of Resource Scope

In a multi-tenant system, every query and action on a resource must be scoped to the authenticated/authorized tenant. Checking the tenant solely in the UI is never enough.

A foundational policy:

```text
resource.tenantId == actor.activeTenantId
```

This condition must be enforced at the application/persistence boundary. Query Repositories should include the tenant in query predicates where appropriate, and Aggregates may hold the tenant ID if it is part of the domain model.

### 7.2. Do Not Trust a Client-Selected Tenant ID

A user may belong to multiple tenants. Selecting an active tenant must be verified to ensure the user genuinely holds membership or access rights to that tenant. Never grab an arbitrary `tenantId` from a request and use it directly as a query scope.

If an API accepts a tenant header, the server must verify membership and construct an `ActorContext` containing the verified tenant. All subsequent use cases rely on that context.

### 7.3. Prevent Cross-Tenant Access at Multiple Layers

You can combine:

- Tenant scoping inside Repositories/queries.
- Authorization policies verifying actor and resource tenants.
- Tenant-scoped unique keys when the domain differentiates IDs per tenant.
- Database row-level security where suitable.
- Cross-tenant access tests for both reads and writes.

Do not rely on a single layer of checks if another access path could bypass it. At the same time, avoid duplicating inconsistent tenant logic everywhere; define a single trusted source for tenant identity and clear enforcement mechanisms.

### 7.4. Avoid Disclosing Resource Existence

When a user lacks access rights, the API can return `403 Forbidden` or `404 Not Found` depending on security policy and UX. For sensitive resources, returning the same response for "does not exist" and "not permitted to know" reduces ID enumeration risk. Stay consistent and ensure responses, logs, or response timings do not inadvertently leak data.

## 8. Permissions Changing Over State and Time

### 8.1. Access Rights Can Change

A user may be allowed to view a document while they are a project member. Once membership is revoked, access must change accordingly. Therefore, do not cache permissions long-term on the client and trust them for every request.

Tokens may contain claims or roles at issuance time. If permissions require immediate revocation, the system needs mechanisms to check current state, token revocation, versions, or appropriate token lifetimes. There is no one-size-fits-all solution; balance revocation latency against lookup cost.

### 8.2. Permission Checks and TOCTOU

TOCTOU (time-of-check to time-of-use) occurs when permissions are checked at one point in time, yet related state changes before the action is actually persisted.

For example:

1. A manager checks that they currently manage department A.
2. The manager's membership is revoked.
3. The in-flight request proceeds to approve an expense for department A.

If business rules require membership to remain valid at approval time, checking only at the beginning of the request may be insufficient. You may need to check within the transaction, use membership/policy versioning, or apply appropriate locking/synchronization.

### 8.3. Consistency of Policies and Data

Policies can rely on data from multiple systems: organizational directories, HR systems, membership services, and business Aggregates. Decide which data must be immediately consistent, which can be eventually consistent, and how to behave when a source is unavailable.

For high-risk decisions such as money transfers or large approvals, you may need to fetch fresh permission data and record the policy version/snapshot of the decision. For lower-risk actions like viewing a display label, caching may be more suitable.

### 8.4. Checking Permissions at Read Time and Write Time

View permission and edit permission are two separate decisions. Someone may be allowed to view data without being permitted to alter it. An update API must never assume permission simply because the user previously loaded the page successfully.

For write use cases, authorization checks must run again on the server when executing the action. For resources whose state changes concurrently, combine authorization with concurrency control and Aggregate invariants.

## 9. Separating System Permissions from Business Rules

### 9.1. Technical Permissions

Permissions such as `user.manage`, `document.export`, and `expense.approve` describe access capabilities. They can be managed by identity/access management or a policy service.

### 9.2. Business Policies

Rules such as "the approver must not be the requester," "amounts above the limit require two-level approval," or "delivered orders cannot be cancelled" are domain policies. They must be represented with domain types and behaviors so another controller cannot bypass them.

### 9.3. Do Not Hardcode Role Names Inside Every Aggregate

If an entity contains code like:

```java
if (actor.role().equals("ADMIN")) {
    // allow
}
```

then the domain model depends on the application's permission scheme. Role names can be renamed, split, or mapped differently across identity providers. It is better for the application/policy layer to translate roles into a meaningful domain decision or capability before invoking behavior.

However, not every role is merely a technical detail. Some roles are true business concepts—for example, "budget owner" or "quality inspector." In such cases, `Approver`, `BudgetOwner`, or `QualityInspector` can be modeled as domain concepts rather than generic role strings.

## 10. Authorization in Asynchronous Tasks and Integrated Systems

### 10.1. Message Consumers Do Not Have a Logged-In User

When a consumer handles `OrderConfirmed`, there is no HTTP principal of the user who placed the order on the current thread. The consumer needs a service identity or system actor with explicit permissions to perform its actions.

Do not impersonate an arbitrary user to bypass authorization. Grant least-privilege permissions to the workload/service identity and record event provenance.

### 10.2. Distinguishing Initiator from Executing Actor

A message may carry:

- `initiatedBy`: the user or service that initiated the original action.
- `publishedBy`: the component that emitted the message.
- `processedBy`: the consumer/service identity processing the message.
- `correlationId`: the workflow identifier.
- `causationId`: the message or command that caused the current event.

These fields support tracing and auditing. `initiatedBy` does not automatically grant permissions to the consumer. The consumer must still be authorized based on its own service identity and policy.

### 10.3. Delegation and Impersonation

An administrator may act on behalf of a user during a support workflow. Distinguish between:

- **Delegation:** a user authorizes another subject within a specific scope and time window.
- **Impersonation:** an administrator temporarily acts under another user's context.

If supported, the system must record both the actual actor and the represented subject, along with the reason, scope, start/end times, and approver if required. Never overwrite the administrator's identity with the user's identity and erase who actually performed the action.

### 10.4. Verify Permissions at Trust Boundaries

Do not trust a message solely because it arrived from an internal broker. Verify the sender, publish/consume rights on the topic/queue, schema, and required data. If a message requests mutating an Aggregate, the consumer must still invoke domain behavior and protect invariants.

## 11. Auditing Authorization Decisions

### 11.1. Why Audit?

For critical actions, the system needs to answer:

- Who requested the action?
- What kind of identity were they authenticated with?
- Which action was requested on which resource?
- Which policy and policy version were evaluated?
- Was the outcome allow, deny, or indeterminate?
- Which key attributes were used?
- When and within which tenant did the decision occur?

Auditing helps investigate incidents, demonstrate compliance, and explain decisions. It must never store passwords, access tokens, secrets, or unnecessary sensitive data.

### 11.2. Distinguishing Access Logs from Business Audits

Access logs record requests, status codes, IPs, or technical telemetry. Business audits record meaningful business decisions or actions, such as `ExpenseApproved`, by whom, and under which policy.

Both log types can be linked via a correlation ID, yet they serve different purposes. A successful HTTP request does not guarantee business state changed; a business event should be recorded based on the actual transaction outcome.

### 11.3. Do Not Let Audits Leak Information

A denial reason can reveal internal details such as department names or another person's approval limits. Separate internal reason codes for auditing from safe messages returned to clients.

Audit logs require read access controls, retention policies, integrity protection, and traceability. Regular users should not be able to edit or delete their own decision history.

## 12. Handling Authorization Failures

### 12.1. Deny by Default

If no matching policy rule exists or permission cannot be determined, deny by default. Never treat policy engine errors, missing data, or timeouts as permission granted.

### 12.2. Distinguishing Denials from System Errors

| Outcome | Meaning | Common handling |
|---|---|---|
| Allowed | Policy confirms permission | Proceed with use case |
| Denied | Sufficient data exists and policy denies access | Return appropriate access error, record audit |
| Indeterminate | Cannot decide due to error or missing data | Fail closed, log/alert, and optionally retry |
| Unauthenticated | No valid identity | Require authentication |
| Resource not found | Does not exist or existence cannot be disclosed | Respond per security policy |
| Domain rule rejected | Has access rights, but action violates domain rules | Return separate business error |

If everything is collapsed into `403`, operators cannot tell policy denials apart from a malfunctioning permission service. If too much detail is returned, clients can probe for information. Keep detailed reasons in audits and return messages matching your threat model.

### 12.3. Do Not Turn Dependency Errors into Default Permissions

If a directory or policy service stops responding, never fall back to `ALLOW` just to preserve availability. Recent decision caches may be used in certain systems, provided age, scope, and risk levels are bounded; stale caches are unsuitable for high-risk actions.

## 13. Performance and Caching Authorization Decisions

### 13.1. Caching Can Improve Performance

Repeated permission evaluations can be cached, especially when policies and memberships change infrequently. Cache keys must include all attributes that influence the decision, such as subject, action, resource scope, tenant, and policy version.

### 13.2. Incorrect Cache Scoping Causes Privilege Leaks

If a cache is keyed only by `userId` while omitting `resourceId` or `tenantId`, an `ALLOW` decision for one resource may be mistakenly reused for another. If cached by role while ignoring resource state, permissions might fail to revoke when the resource changes status.

### 13.3. Revocation and Invalidation

When roles, memberships, or policies change, caches must be invalidated or expire per policy. For high-risk permissions, direct checks or version/revocation counters may be required. No single TTL fits every type of decision.

## 14. Testing Authentication and Authorization

### 14.1. Testing the Authentication Boundary

Test expired tokens, invalid issuers/audiences, invalid signatures, missing credentials, and accurate principal mapping. These tests typically belong to the security adapter or middleware integration tests.

### 14.2. Testing Authorization Policies

For each policy, test both allow and deny cases:

```java
@Test
void managerCanApproveWithinOwnDepartmentAndLimit() {
    ApproverProfile manager = managerOf("sales", Money.of(20_000_000));
    Expense expense = submittedExpense("sales", Money.of(12_000_000));

    assertTrue(policy.evaluate(manager, expense).allowed());
}

@Test
void managerCannotApproveExpenseAboveLimit() {
    ApproverProfile manager = managerOf("sales", Money.of(20_000_000));
    Expense expense = submittedExpense("sales", Money.of(25_000_000));

    assertFalse(policy.evaluate(manager, expense).allowed());
}
```

Include cases for different departments, self-approval, different tenants, revoked memberships, invalid resource states, and missing context data.

### 14.3. Testing Aggregate Invariants Independently

Invoke domain behaviors directly to verify that rules like "a requester cannot self-approve" or "a rejected request cannot be approved again" remain protected even if an application service or policy is invoked incorrectly.

### 14.4. Testing the Full Use Case

Verify that valid requests pass through authentication, authorization, domain policies, the Aggregate, and the Repository. Verify that unauthorized requests do not alter data. Verify that actor/tenant cannot be spoofed via client-sent fields.

### 14.5. Testing TOCTOU and Concurrency

Simulate membership or resource status changing between policy evaluation and transaction write. Determine whether the system must reject, retry, or accept the evaluated permission snapshot. For high-risk actions, test versioning/locking or re-verification within the transaction.

### 14.6. Testing Asynchronous Tasks

Verify that the service identity has the proper permissions, that the consumer does not treat `initiatedBy` as a credential, that message tenants cannot be forged, and that audits preserve both the initiator and the executing service.

## 15. Complete Use Case Flow Example

Suppose an employee submits an expense request and a manager approves it. Rules:

- The manager must be authenticated.
- The manager must have permission to approve expenses.
- The manager must belong to the same tenant and department as the request.
- The requester cannot self-approve.
- The amount must be within the manager's limit; amounts exceeding it require another approval tier.
- The request must be in `SUBMITTED` status.

```mermaid
sequenceDiagram
    participant U as Manager
    participant A as Authentication Middleware
    participant H as ApproveExpense Handler
    participant Z as Authorization Policy
    participant R as Expense Repository
    participant P as Approval Domain Policy
    participant E as Expense Aggregate

    U->>A: Request approve(expenseId)
    A->>A: Verify credential and build ActorContext
    A->>H: Command + authenticated actor
    H->>R: Load Expense in actor tenant scope
    R-->>H: Expense Aggregate
    H->>Z: Check permission and resource access
    Z-->>H: ALLOW / DENY
    H->>P: Evaluate department, self-approval and limit
    P-->>H: Eligible / Rejected
    H->>E: approve(actorId, comment, time)
    E->>E: Check status and domain invariants
    H->>R: Save Aggregate
    R-->>H: Commit
```

The diagram shows the primary responsibilities. Some checks may be combined or reordered depending on transaction requirements, but resource scope checks and Aggregate invariants must never be skipped.

Example application handler:

```java
public void handle(ApproveExpenseCommand command) {
    UserActor actor = actorProvider.currentUser();

    Expense expense = expenseRepository
        .findByIdAndTenant(command.expenseId(), actor.activeTenantId())
        .orElseThrow(ExpenseNotFound::new);

    authorization.requireAllowed(
        actor,
        Action.APPROVE_EXPENSE,
        ResourceRef.expense(expense.id(), expense.tenantId())
    );

    ApproverProfile profile = approverDirectory.getProfile(actor.userId());
    approvalPolicy.requireEligible(profile, expense);

    expense.approve(actor.userId(), command.comment(), clock.instant());
    expenseRepository.save(expense);
}
```

In a system with transactions and concurrent permission updates, clearly define which snapshot is used to read profile/membership data and whether version verification is needed before commit. If the condition "manager still belongs to the department" must hold at the exact moment of approval, include it in an appropriate consistency strategy.

## 16. Common Mistakes

**Checking only whether the user is logged in.** Authentication does not prove the user is permitted to perform every action. Each use case needs appropriate authorization.

**Treating roles as absolute rights.** Roles often need to be combined with tenant, resource, status, limits, and organizational relationships.

**Trusting client-sent `userId` or `tenantId`.** Extract the actor from the verified principal and verify tenant membership on the server.

**Checking only in the UI or controller.** Other invocation paths can bypass it. Place checks at the application boundary and protect invariants in the Aggregate.

**Putting JWTs or security framework details into Entities.** This couples the domain to infrastructure. Translate necessary information into semantic actor and policy types.

**Checking permissions while ignoring domain state.** Even an authorized user cannot approve an already-cancelled or already-processed request.

**Checking invariants while ignoring the actor.** An Aggregate may be in a valid state, yet the action was requested by an unauthorized person.

**Using an `isAdmin` boolean as the sole context.** It fails to express action, resource, tenant, or decision reasons. Use strongly typed policies and decisions.

**Failing open when the policy service fails.** If permission cannot be determined, deny execution by default; handle system errors separately.

**Ignoring TOCTOU.** Membership or resource state can change between check and write. Determine consistency requirements and apply appropriate versioning/transactions.

**Failing to distinguish actor from initiator in messages.** A consumer runs under a service identity; the initiator is audit/tracing metadata, not self-granted authority.

**Caching permissions without resource/tenant/policy version.** Incomplete cache keys can allow an `ALLOW` decision to be applied to the wrong scope.

## 17. Workflow for Designing Authorization for a Use Case

You can apply the following steps:

```mermaid
flowchart TD
    A[Choose Use Case and Action] --> B[Identify Subject/Actor from auth source]
    B --> C[Define Resource and Tenant scope]
    C --> D[List Context and trusted data sources]
    D --> E[Choose RBAC, ABAC, ReBAC, or combination]
    E --> F[Separate permissions from domain invariants]
    F --> G[Place policies at application/domain boundary]
    G --> H[Aggregate checks state and invariants]
    H --> I[Audit, concurrency, and error handling]
    I --> J[Test allow/deny, tenant, TOCTOU, and async]
```

Questions to answer:

1. Is the actor a user, a service, or a system process?
2. Where is identity verified and which claims are trusted?
3. What is the specific action?
4. Which tenant or owner does the resource belong to?
5. Do permissions depend on roles, attributes, or relationships?
6. Where does policy data come from and how stale can it be?
7. Which rules are authorization and which are domain invariants?
8. Is there any write path that could bypass checks?
9. Could permissions be revoked between check and commit?
10. If a policy dependency fails, how does the system respond?
11. Which decisions require auditing and which reasons/versions are recorded?
12. How do asynchronous tasks use service identities and trace the initiator?

## 18. Checklist

Before finalizing a use case with authorization, verify:

- [ ] Authentication verifies credentials and builds a trusted principal.
- [ ] Actor is extracted from the security context, never trusting client-declared identity.
- [ ] Action and Resource are clearly identified.
- [ ] Tenant/resource scope is verified on the server.
- [ ] Policy considers all necessary roles, attributes, and relationships.
- [ ] Technical permissions are separated from domain invariants.
- [ ] Aggregate protects state and domain rules across all write paths.
- [ ] Tokens and security frameworks are not embedded directly in domain entities.
- [ ] Missing permissions or indeterminate policy outcomes fail closed.
- [ ] Access denials are distinguished from system failures and business rejections.
- [ ] TOCTOU, permission revocation, and concurrency are addressed.
- [ ] Cache keys include subject, action, resource, tenant, and policy version as needed.
- [ ] Async tasks run under least-privilege service identities.
- [ ] Audits preserve actor, resource, action, decision, and policy version as needed.
- [ ] Tests cover allow/deny, cross-tenant access, invariants, TOCTOU, and message consumers.

## 19. Self-Check Questions

1. How does authentication differ from authorization?
2. Why might a user with the `Manager` role still not be permitted to approve every Expense?
3. How do RBAC, ABAC, and ReBAC differ?
4. Where should the rule "a requester cannot self-approve" be enforced?
5. Why should JWTs or framework role strings not be placed inside Aggregates?
6. When should permissions be checked inside a transaction rather than only at the beginning of a request?
7. Why can `tenantId` in a request not be automatically trusted?
8. Which identity should a message consumer use, and what is `initiatedBy` stored for?
9. What does fail closed mean when the policy service is unavailable?
10. What consequences can arise from an authorization cache missing `resourceId` or `tenantId`?

**Suggested Answers:**

- Question 1: Authentication verifies who is accessing; authorization decides what the subject is allowed to do on a specific resource in a given context.
- Question 2: Permission may depend on tenant, department, limits, relationships with the resource, status, and self-approval rules.
- Question 3: RBAC is based on roles; ABAC is based on subject/resource/action/environment attributes; ReBAC is based on relationships between subject and resource.
- Question 4: It is a domain process invariant/rule that must be enforced within the Aggregate or a domain policy used by all write paths, not just the UI.
- Question 5: Tokens and role strings are infrastructure details that can change across identity providers. The domain should receive semantic, stable actors and policies.
- Question 6: When memberships, resource status, or permission conditions can change between checking and commit, and the business requires permissions to still hold at write time.
- Question 7: A client could swap tenant IDs to probe or access another tenant's data. The server must verify membership and construct a trusted context.
- Question 8: The consumer uses its own service/workload identity; `initiatedBy` records the user or service that initiated the flow for auditing, not as a credential granting authority.
- Question 9: If permission cannot be proven due to error or missing data, deny the action; log the system error and handle retries appropriately.
- Question 10: An `ALLOW` decision for one resource or tenant could be mistakenly reused for another resource, causing unauthorized access.

## Conclusion

A secure use case combines three layers of responsibility: authentication verifies the actor; authorization decides whether the actor has permission to perform the action on the resource in the current context; Aggregates and domain policies protect business rules. RBAC, ABAC, and ReBAC can be combined as needed, provided every attribute used for decisions comes from a trusted source. Enforce tenant scope on the server, account for revoked permissions and TOCTOU, use service identities for asynchronous tasks, record controlled audits, and test both allow and deny paths. When every rule sits at its proper boundary, the system maintains a clear domain model while avoiding reliance on easily bypassed UI checks.
