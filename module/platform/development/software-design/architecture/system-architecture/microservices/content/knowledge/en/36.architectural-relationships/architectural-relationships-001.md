# Microservices and SOA: Comparing Goals and Integration Mechanisms

> **Topic:** Software Design Architecture → System Architecture → Microservices → Architectural Relationships.
>
> **Central Question:** Both microservices and Service-Oriented Architecture (SOA) organize systems around services with interfaces that communicate over a network. So how do they compare in terms of goals, granularity, ownership, governance, integration, and operations? When should you choose each approach, and why can't you just look at the presence of REST APIs or an ESB to conclude whether a system is microservices or SOA?

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain SOA and microservices as service-oriented architectural approaches, identifying their overlap and common differences.
2. Compare their goals: integrating business capabilities across an organization versus developing, deploying, and operating small components with high autonomy.
3. Distinguish between service boundary, service granularity, bounded context, business capability, and deployment unit.
4. Understand the roles of an Enterprise Service Bus (ESB), integration platform, API Gateway, message broker, event streaming, and service mesh.
5. Evaluate orchestration/choreography, synchronous/asynchronous integration, and their impact on coupling, latency, reliability, and observability.
6. Compare how contract, schema, data ownership, security, versioning, and governance are managed in SOA and microservices models.
7. Recognize misconceptions such as "SOA always uses an ESB", "microservices don't need governance", "REST is microservices", or "every service must have its own database server".
8. Select an architecture based on organizational scale, domain boundaries, legacy landscape, platform maturity, compliance, team topology, and rate of change.
9. Plan an evolutionary path from an existing monolith or SOA to microservices without creating a distributed monolith.
10. Design integration mechanisms suited to the workflow, data, SLA, and failure semantics of each use case.

**Terminology Note:** SOA does not have a single implementation definition used identically by all organizations. Some literature uses SOA broadly to encompass microservices; some uses SOA to refer to an enterprise integration model with shared services and centralized governance. This lesson outlines common tendencies for comparison rather than treating them as immutable laws.

## 2. The Big Picture

Both SOA and microservices place the service at the center: a component that provides a capability through a contract for other components to consume. Both can use HTTP, gRPC, messaging, events, schema registries, service discovery, and API management.

The differences typically lie in **design goals and organizational execution**:

- SOA often emerges in the context of integrating multiple systems across an enterprise, reusing business capabilities, standardizing contracts, and managing information flows between applications.
- Microservices typically emphasize small services aligned with bounded contexts, team ownership, independent deployment, data autonomy, automation, and the ability to change rapidly.

A common enterprise-integration-style SOA diagram:

~~~text
 CRM ─────┐
 ERP ─────┼──► Enterprise Integration Layer / ESB
 Billing ─┤             │
 HR ──────┘             ├──► Customer Service
                        ├──► Order Service
                        ├──► Billing Service
                        └──► Notification Service
~~~

A common team/domain-autonomy-oriented microservices diagram:

~~~text
                    API Gateway / Edge
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
         Customer Team  Order Team  Catalog Team
              │            │            │
          Customer DB    Order DB    Catalog DB
              │            │            │
              └────────────┴────────────┘
                    Events / APIs
                           │
                 Payment / Fulfillment
                  owned by their teams
~~~

The second diagram does not mean all microservices must connect directly to one another or cannot use an integration platform. Nor does the first diagram mean every SOA must have a central ESB.

## 3. What Is SOA?

**Service-Oriented Architecture (SOA)** is a way of organizing a system into services that provide business or technical capabilities through interfaces/contracts so other applications and processes can consume them.

SOA typically addresses problems such as:

- Multiple legacy applications needing to exchange data.
- A capability (e.g., Customer, Billing, Identity) used by multiple systems.
- An enterprise wanting to standardize integration and protect interfaces.
- Business processes spanning multiple applications/units.
- Needing to manage schema, security, routing, transformation, and auditing at the organizational level.
- Certain systems changing slowly, with different release cycles and technology stacks.

### 3.1. Services in SOA

A service typically publishes a contract containing:

- Operations and message schemas.
- Protocol and transport.
- Authentication/authorization.
- Error semantics.
- QoS/SLA, timeouts, and retries.
- Versioning and deprecation policy.
- Ownership and change processes.

A service may be implemented with various technologies, while consumers depend on the published contract rather than the internal implementation.

### 3.2. Reusable Business Capability

For example, an organization has a CRM, website, mobile app, and ERP. All four systems need to look up Customer data. Instead of each application maintaining its own customer master, a Customer capability can provide a shared API or service contract.

~~~text
CRM ────────────┐
Mobile App ─────┼──► Customer Capability
Web Store ──────┤          │
ERP ────────────┘          ▼
                       Customer Data
~~~

The potential benefit is reducing duplicated logic and establishing a single place to manage business rules. The risk is that the Customer service becomes a bottleneck if too many consumers depend on an interface that lacks capacity or whose governance changes too slowly.

### 3.3. SOA Is Not a Protocol

SOA is not synonymous with SOAP, XML, WSDL, or ESB. Those are technologies/mechanisms commonly used in certain SOA implementations. SOA can also use REST/JSON, gRPC, messaging, or event-driven integration.

## 4. What Are Microservices?

**Microservices architecture** organizes an application into relatively small services, each focused on a meaningful business scope and capable of being developed, deployed, scaled, observed, and operated with an appropriate degree of independence.

Common characteristics:

- Clear business capability or bounded context.
- A team responsible for the full lifecycle of the service.
- Independent deployment unit.
- Stable contracts with controlled evolution.
- Dedicated data ownership; other services do not arbitrarily write to internal storage.
- Automation for build, test, deploy, monitoring, and rollback.
- Failure isolation, timeouts, retries, circuit breakers, and backpressure.
- Ability to scale according to workload.
- Cross-service observability.

### 4.1. "Micro" Refers to Scope of Responsibility

There is no official line-of-code count or database size that defines a microservice. A service that is too small can force a simple workflow through many network hops. A service that is too large can hold multiple unrelated domains and cannot be deployed independently.

A reasonable boundary usually encloses a cohesive set of business rules/invariants with clear ownership and contracts.

### 4.2. Team Autonomy Is Essential

A microservice is considered independent when a team can modify, test, deploy, and handle incidents within its scope without frequent coordination with multiple other teams.

If the Order Service and Payment Service always have to deploy together, update the same table, and a small change requires multiple teams to edit code simultaneously, the system may be a **distributed monolith** even though it is split across multiple processes.

### 4.3. Microservices Are Not Just Many REST Endpoints

A monolith with 50 REST controllers is still a monolith if it is a single deployment unit. An SOA system with small, independently deployed services may share many characteristics of microservices. You must examine boundaries, ownership, data, deployment, and operations—not endpoint counts.

## 5. Commonalities Between SOA and Microservices

Both share important principles:

1. **Service contract:** consumers use a defined interface and do not depend on internal implementation.
2. **Loose coupling:** minimize direct dependency on the provider's internal structure.
3. **Interoperability:** services can communicate over network/protocol or message contracts.
4. **Business capability:** services should reflect meaningful capabilities, not merely technical functions.
5. **Selective reuse:** a capability can serve multiple consumers if contracts and ownership are appropriate.
6. **Security:** authentication, authorization, data protection, and auditing at boundaries.
7. **Governance:** rules for naming, versioning, schemas, lifecycle, and ownership.
8. **Observability:** measuring traffic, errors, latency, saturation, and tracing flows across services.
9. **Reliability:** timeouts, retries, idempotency, circuit breaking, and recovery.
10. **Evolution:** a service can change its implementation as long as its contract remains compatible.

Therefore, contrasting "SOA is old, microservices are new" is overly simplistic. A well-designed SOA can be modern, event-driven, and cloud-native. A microservices system can repeat old mistakes if governance and integration are poorly designed.

## 6. Comparing Architectural Goals

| Aspect | Enterprise-oriented SOA | Autonomy-oriented Microservices |
| --- | --- | --- |
| Primary problem | Integrating applications and capabilities across the organization | Accelerating development and operations of domains/services |
| Organizational unit | Enterprise service/business capability | Team-owned bounded context or capability |
| Reuse | Often emphasizes shared capabilities | Reuse via contracts, avoiding shared services becoming bottlenecks |
| Governance | Can be more centralized at enterprise level | Typically decentralized within shared guardrails/platform |
| Deployment | May be independent or follow release windows | Emphasizes independent deployment |
| Data | May include master/shared data services | Emphasizes per-service DB/schema ownership |
| Integration | ESB/integration platform, APIs, messaging | APIs, messaging, events, gateway, mesh |
| Team ownership | May align by application or service provider | Typically stream/domain-aligned with end-to-end responsibility |
| Scaling | By capability or integrated system | By service/workload |
| Failure isolation | Depends on topology and integration design | A primary goal requiring explicit design |
| Technology | Can be diverse with enterprise standards | Can be diverse, typically standardized via golden paths |
| Governance | Shared policies may be detailed | Guardrails and team contract ownership, supported by platform |

These are common tendencies. An organization can practice SOA with independent deployment and clear team ownership; a large microservices system also needs enterprise governance for data, security, and API lifecycle.

## 7. Differences in Service Granularity

### 7.1. SOA Often Groups Broadly Reusable Capabilities

For example:

~~~text
Enterprise Customer Service
  ├── Customer Profile
  ├── Customer Search
  ├── Customer Classification
  └── Customer Master Data
~~~

A Customer service may serve many applications across the organization. It might be designed as a relatively large domain service or a suite of APIs.

### 7.2. Microservices Often Split by Bounded Context

An organization might distinguish:

- Customer Identity.
- Customer Profile.
- Customer Support.
- Customer Loyalty.
- Billing Account.

These concepts may all contain a `customerId`, but their business rules and ownership differ. Splitting them into deployables requires reasons related to change rate, data, scaling, security, or ownership; having five bounded contexts does not automatically mean creating five processes.

### 7.3. Overly Coarse and Overly Fine Granularity

| Type | Symptoms | Risks |
| --- | --- | --- |
| Service too large | Multiple domains and teams modifying the same unit | Internal coupling, slow releases |
| Service too small | Every CRUD/action becomes a service | Excessive network hops, orchestration, and on-call burden |
| Cohesive capability | One clear business responsibility | Enables stable ownership and contracts |
| Shared utility service | Used in many places without clear owner/SLI | Becomes a bottleneck and single point of failure |

### 7.4. Granularity Is a Context-Dependent Decision

A Payment domain may initially need only a single service. As workload and ownership mature, Payment Authorization, Settlement, and Refund can be separated if they have distinct invariants, data lifecycles, and operational needs. They can also remain in one service if they frequently change together and require closely coupled transactions/consistency.

## 8. Integration: ESB and the Role of an Integration Platform

An **Enterprise Service Bus (ESB)** is a type of integration middleware that supports routing, message transformation, protocol mediation, and sometimes orchestration between applications/services.

A typical diagram:

~~~text
CRM ──SOAP/XML──┐
ERP ──JMS───────┼──► ESB ──► Customer Service
Billing ──FTP───┤       ├──► Order Service
Legacy ──DB link┘       └──► Notification
~~~

An ESB is useful when an organization must integrate many legacy systems, diverse protocols and message formats, or needs a centralized point to manage transformation/routing.

### 8.1. Common Functions

- Protocol mediation: SOAP, JMS, HTTP, file transfer.
- Message transformation: XML↔JSON, field mapping, code translation.
- Routing: selecting endpoints based on message/header/business rules.
- Orchestration: coordinating certain workflows.
- Security mediation: identity propagation, policy enforcement.
- Monitoring/audit: tracking messages and integration flows.
- Adapters/connectors to legacy systems.

Not every ESB provides all of these functions, and not every SOA implementation uses an ESB.

### 8.2. Risks of a Centralized ESB

If all requests and business logic pass through a single integration hub:

- The hub becomes a throughput/latency bottleneck.
- A single outage can impact multiple capabilities.
- Transformation rules drift away from service owners.
- Small changes require middleware team approval.
- Business logic becomes hard to test independently.
- Debugging a workflow requires understanding both ESB routes and service implementations.
- Versioning and releases become centralized.

An ESB can manage integration concerns, but should not quietly become the owner of all business rules.

### 8.3. Lightweight Integration

In many microservices systems, integration is commonly distributed across:

- API Gateway for north-south traffic.
- Message broker/event streaming for asynchronous communication.
- Direct HTTP/gRPC for request/response.
- Service mesh for traffic policies, mTLS, and telemetry.
- Adapters/anti-corruption layers at legacy boundaries.

These components can still be shared platform infrastructure; "lightweight" does not mean governance is unnecessary.

## 9. How API Gateway Differs from ESB

| Aspect | API Gateway | ESB / Integration Middleware |
| --- | --- | --- |
| Typical placement | System edge or API boundary | Between applications/services |
| Primary focus | API exposure and traffic control | Protocol/message integration |
| Functions | Routing, auth, rate limiting, TLS, request policies | Routing, transformation, mediation, adapters |
| Consumers | Web/mobile/partner/service clients | Applications/services and legacy systems |
| Payload transformation | Possible, but should be limited | Can be a primary capability |
| Orchestration | Typically avoids complex business orchestration | Supported by some products |
| Failure impact | Can affect multiple entry points | Can affect multiple integration paths |

An API Gateway does not become an ESB simply by doing routing. Likewise, an ESB does not automatically replace API management for external consumers. A system may use both with clear boundaries.

### 9.1. Gateways Should Not Contain Heavy Domain Logic

For example, having the Gateway authenticate a token, route `§POST /orders§` to the Order Service, and apply rate limits is appropriate. If the Gateway calculates discounts, updates inventory, calls Payment, and writes to the Order DB, it is turning into an application orchestrator/monolith at the edge.

### 9.2. BFF and API Composition

A Backend-for-Frontend can aggregate APIs for a specific UI. A BFF serves presentation and aggregation needs; avoid placing authoritative logic from multiple domains into a layer without clear ownership.

## 10. SOA Governance vs. Microservices Governance

Enterprise-level SOA typically emphasizes standardization and control over shared interfaces:

- Service registry/catalog.
- Naming and schema conventions.
- Enterprise canonical data models.
- API lifecycle/versioning.
- Security policies.
- Reuse and duplication control.
- Integration standards.
- Approval for shared capabilities.

Microservices typically aim to delegate more decision-making power to teams:

- Teams design APIs/events within guardrails.
- Teams own service SLOs and on-call.
- CI/CD automatically checks contracts/security.
- Platform provides default patterns.
- Architecture reviews focus on boundaries, risks, and shared standards.
- Consumers/providers coordinate versioning via deprecation windows.

### 10.1. Over-Centralization

An enterprise architecture board approving every field or endpoint can increase lead time and prevent teams from experimenting. If a new service must wait weeks just to change an optional field, governance becomes a bottleneck.

### 10.2. Over-Decentralization

Conversely, if every team defines identity, currency, timestamps, error semantics, and trace propagation differently, integration becomes difficult. Microservices still require shared standards for cross-cutting organizational concerns.

### 10.3. Guardrails Instead of Gatekeeping Every Decision

A balanced approach:

- Mandatory standards for security, identity, auditing, data classification, and contract compatibility.
- Golden paths for runtime, logging, tracing, CI/CD, and secrets.
- Autonomy for domain modeling and implementation.
- Deep reviews when changes affect multiple teams, sensitive data, or public contracts.
- Architecture Decision Records for choices with long-term impact.

## 11. Data Ownership and Database Coupling

### 11.1. Traditional SOA May Have Shared Data Services

Some enterprise implementations use a Customer Master or Product Master as a shared data source, with multiple systems integrating through an interface. This can be a reasonable way to manage master data, provided load, availability, and data semantics are managed.

### 11.2. Microservices Emphasize Database Ownership

Each service controls the schema and write path of its authoritative data. Other services use APIs, events, or projections; they do not directly query internal tables.

~~~text
Customer Service → Customer DB
Order Service    → Order DB
Payment Service  → Payment DB
Inventory Service→ Inventory DB
~~~

### 11.3. Not Every Service Requires a Separate Database Server

Services can share a physical cluster while separating databases/schemas, roles, grants, migrations, and ownership. Physical isolation increases when distinct capacity, security, or failure boundaries are needed.

### 11.4. Canonical Data Model

SOA integration can use a canonical model to reduce the number of mappings among multiple applications. For example, each system transforms to and from a common Customer schema when exchanging data.

The advantage is avoiding a combinatorial explosion of mappings. The risk is that the canonical model becomes too large and hard to change, forcing every domain to wait on a single enterprise model.

In microservices, contracts are typically designed around bounded contexts; value standards (currency, time, identifiers) may be shared, while avoiding a global DTO that forces identical semantics across every domain.

### 11.5. When Is a Canonical Model Beneficial?

- There are many legacy systems with differing schemas.
- Master data requires centralized governance.
- Partner integrations require a unified format.
- The organization has data stewardship capabilities and a schema evolution process.
- The model is sufficiently stable and has an owner.

### 11.6. When Does a Canonical Model Become a Burden?

- Every domain is forced to use the same entity despite differing meanings.
- Every change requires enterprise-wide approval.
- The model accumulates many optional fields and confusing enums.
- Consumers depend on unrelated fields.
- Contract releases are blocked by a central group.

## 12. Synchronous and Asynchronous Integration

Both SOA and microservices can use both communication styles.

### 12.1. Request/Response

~~~text
Order Service ──HTTP/gRPC──► Payment Service
       │                           │
       │◄──── AuthorizationResult ─┘
~~~

Appropriate when the caller needs a result immediately to continue a decision. Examples include permission checks, price calculation, and payment authorization.

Benefits:

- Flow is straightforward for simple requests.
- Caller receives a direct response.
- Contracts clearly express status/results.
- Suits operations requiring immediate feedback.

Risks:

- Runtime coupling.
- Cumulative latency and tail latency.
- Provider unavailability can cause caller failures.
- Retry amplification.
- Deep call chains.
- Cross-service transactions are not automatically atomic.

### 12.2. Message/Event

~~~text
Order Service ──OrderCreated──► Broker
                                  │
                     ┌────────────┼────────────┐
                     ▼            ▼            ▼
                Fulfillment   Notification  Analytics
~~~

Appropriate when consumers can process later, fan-out is needed, or the producer should not depend on the availability of all consumers.

Benefits:

- Decouples producer and consumer processing times.
- Absorbs bursts via queues.
- Fan-out to multiple consumers.
- Easily extends read models and integration flows.

Risks:

- Eventual consistency.
- Duplicate/out-of-order delivery.
- Schema evolution.
- Queue lag and DLQs.
- Harder workflow debugging.
- Requires idempotency, replay, and ownership.

### 12.3. Choose Based on Semantics

Do not choose asynchronous communication simply because it seems "modern". If a user needs immediate confirmation of a mandatory operation, a clear response/operation status contract is required. If a confirmation email can be sent afterward, events are more suitable.

### 12.4. Hybrid Integration

A checkout flow might use synchronous APIs to authorize/validate and asynchronous events to send emails and update analytics. Good architecture chooses the protocol per business operation rather than forcing a single mechanism across every edge.

## 13. Orchestration and Choreography

### 13.1. Orchestration

An orchestrator controls the workflow sequence:

~~~text
Checkout Orchestrator
   ├──► Inventory.reserve()
   ├──► Payment.authorize()
   ├──► Order.confirm()
   └──► Fulfillment.start()
~~~

Benefits:

- Centralized workflow visibility.
- Clearer ordering, timeouts, and compensation.
- Single place to manage progress state.
- Easy to model approval/human steps.

Risks:

- Orchestrator can become a central business bottleneck.
- Coordination logic can bloat.
- Services become coupled to a workflow coordinator.
- Orchestrator requires persistence/recovery.

### 13.2. Choreography

Services react to events:

~~~text
OrderCreated
    │
    ▼
Inventory reserves stock
    │
    ▼
InventoryReserved
    │
    ▼
Payment authorizes
    │
    ▼
PaymentAuthorized
    │
    ▼
Order confirms
~~~

Benefits:

- Producer does not need to know every consumer.
- Easy fan-out and addition of event consumers.
- Avoids an oversized orchestrator.
- Domain events express facts that have occurred.

Risks:

- Distributed workflow is harder to visualize.
- Event cycles/feedback loops.
- Requires managing correlation, timeouts, retries, and compensation.
- Business processes can be hard to modify if many hidden consumers exist.

### 13.3. Both SOA and Microservices Can Use Either

Do not treat "SOA = orchestration, microservices = choreography" as a rule. An SOA can be event-driven; a microservices system can use a saga orchestrator. The decision depends on workflow complexity and control requirements.

### 13.4. Choosing a Style per Workflow

- Linear workflow needing clear auditing and state: orchestration may fit.
- Event fan-out with independent consumers: choreography fits.
- Long-running workflow with human approvals/compensation: a durable orchestrator or workflow engine can help.
- Simple single call: a direct API is sufficient.

## 14. Enterprise Integration Example: CRM, ERP, and Billing

An enterprise has:

- CRM managing customers and sales opportunities.
- ERP managing purchase orders, inventory, and accounting.
- Billing managing invoices.
- Customer Portal for customers.
- Data Warehouse for reporting.

An SOA-style integration architecture:

~~~text
CRM ─────────────┐
ERP ─────────────┼──► Integration Platform / ESB
Billing ─────────┤          │
Portal ──────────┘          ├── Customer Master
                            ├── Order Capability
                            ├── Invoice Capability
                            └── Reporting Feed
~~~

The ESB/adapters can transform CRM/ERP schemas and route messages. Service capabilities need clear owners, SLAs, and contracts.

### 14.1. When This Approach Helps

- Legacy systems have disparate protocols and data formats.
- Multiple applications must integrate across enterprise processes.
- A specialized integration team exists.
- Master data and audit requirements are centrally governed.
- Replacing all legacy systems at once is unfeasible.

### 14.2. Safeguards Needed

- The ESB must not hold all domain logic without clear ownership.
- Shared Customer capability needs adequate capacity/SLOs.
- Transformation mappings must be versioned.
- Do not allow integration flows to write directly to every database.
- Monitoring must maintain correlation across each hop.
- A plan must exist to eventually replace legacy connectors/adapters.

## 15. Microservices Example: Cloud-Native E-Commerce

~~~text
Web/Mobile
    │
API Gateway
    │
    ├──► Catalog Service ──► Catalog DB
    ├──► Cart Service ─────► Cart Store
    ├──► Order Service ────► Order DB
    ├──► Inventory Service ► Inventory DB
    └──► Payment Service ──► Payment DB
                   │
                   ▼
               Event Broker
                ├──► Fulfillment
                ├──► Notification
                └──► Analytics
~~~

Teams can own domains/services and deploy on their own cadence. The platform supports Kubernetes, CI/CD, secrets, observability, schema registries, and traffic management.

### 15.1. Potential Benefits

- Order can deploy without releasing Catalog if contracts remain compatible.
- Inventory scales with reservation volume.
- Notification workers scale with queue lag.
- Payment has dedicated security/compliance controls.
- A failing service can be isolated if timeouts/fallbacks are properly designed.

### 15.2. Costs to Manage

- More deployments and runtime resources.
- Data consistency/eventual consistency.
- Distributed tracing and incident response.
- Versioning, retries, and idempotency.
- Network/security configuration.
- Platform/observability costs.
- Team capacity and on-call load.

Without adequate automation platforms and ownership, this system can be more costly than a modular monolith.

## 16. Governance: Central Standards vs. Team Autonomy

### 16.1. Enterprise Standards

Standards that should generally be unified:

- Identity and service authentication.
- Encryption, secrets, certificate lifecycle.
- Audit/logging requirements.
- Data classification and retention.
- API/event schema compatibility.
- Error semantics and correlation IDs.
- SLOs/incident severity.
- Network segmentation and threat modeling.
- Approved runtime/security baselines.

### 16.2. Decisions Domain Teams Can Make

- Domain models and aggregate boundaries.
- Internal data schemas.
- Implementation language within approved choices.
- Sync/async per use case.
- Release cadence.
- Internal libraries and testing strategies.
- Cache/read model design.
- Feature flags and rollout policies.

### 16.3. Risk-Based Governance

Public APIs, payment data, identity, cross-region PII, or breaking event schemas require deeper review than an internal optional field. Guardrails should automate what can be checked rather than turning every decision into a meeting.

### 16.4. Service Catalog and Contract Registry

Whether SOA or microservices, an organization needs to know:

- What a service does.
- Owner team/on-call rotation.
- API/event contracts.
- Consumers and criticality.
- SLOs, dashboards, and runbooks.
- Data classification and dependencies.
- Version/deprecation lifecycle.

A catalog helps reduce "service sprawl" and identify the right contacts during incidents.

## 17. API Lifecycle and Versioning

A service contract has a lifecycle:

~~~text
Design → Publish → Adopt → Evolve → Deprecate → Retire
~~~

Both SOA and microservices need:

- Explicit versioning.
- Backward compatibility.
- Consumer/provider contract tests.
- Deprecation windows.
- Change notifications.
- Migration guides.
- Usage telemetry.
- Owners and retirement dates.

### 17.1. Versioning Is Not Just /v1 and /v2

Versioning can occur via URL, media type, schema registry subject, event schema version, or compatibility policy. What matters is that consumers know which contract is in use and how to upgrade.

### 17.2. Additive Changes Can Also Break Consumers

Adding an optional field can break strict JSON parsers. Adding an enum value can break consumer `switch` statements lacking defaults. Changing semantics or units can be dangerous even if the schema still parses.

### 17.3. Shared Canonical Schemas

In enterprise integration, canonical schemas can reduce mappings but easily become bottlenecks. In microservices, domain-specific contracts reduce semantic coupling; a controlled set of shared primitives such as currency/time/identifiers may still be needed.

## 18. Service Discovery and Registry

### 18.1. Service Registry

A registry can store service endpoints, contracts, owners, and metadata. In SOA, a registry may be governed at the enterprise level so consumers can discover capabilities.

### 18.2. Runtime Discovery

In Kubernetes, service DNS/Endpoints/EndpointSlices or a service mesh can support discovery and routing. This is runtime discovery, distinct from a catalog describing ownership and contracts.

### 18.3. Don't Confuse a Registry with a Load Balancer

A registry tracks published services or endpoints. A load balancer selects backends and routes traffic. An API catalog helps developers understand contracts. These three functions may be integrated in one platform, but the concepts are distinct.

### 18.4. Service Sprawl

Having too many services with no clear owners, unclear consumers, or unmaintained contracts hinders discovery. A lifecycle is required: create, publish, monitor usage, deprecate, and retire.

## 19. Reliability and Fault Isolation

Both architectures must design for network and dependency failures.

### 19.1. Timeouts and Deadlines

Every call needs a sensible timeout, propagating deadlines across layers while leaving sufficient budget for processing/responses. Timeouts that are too long hold threads/connections; timeouts that are too short cause false failures and retries.

### 19.2. Retries and Idempotency

Retries are only suitable for likely transient errors and safe operations. `POST` requests creating payments/orders require idempotency keys or deduplication at the owner. Multi-layer retries can amplify load.

### 19.3. Circuit Breakers and Bulkheads

Circuit breakers limit calls to degraded dependencies. Bulkheads isolate concurrency/pools so one dependency cannot exhaust all resources. Both require appropriate metrics, thresholds, and recovery policies.

### 19.4. Backpressure and Load Shedding

Bounded queues, rate limits, concurrency limits, and controlled rejections protect downstream services. Returning `202` does not mean a workflow is complete; pending states and appropriate SLOs are needed.

### 19.5. Failure Domains

A central ESB can be a single point of failure without HA/scaling. A mesh/gateway or broker in microservices can also be a shared dependency. Service count alone does not guarantee fault isolation.

## 20. Security and Trust Boundaries

### 20.1. SOA Integration

An integration platform can perform central mediation for identity, protocol translation, and auditing. Avoid having services over-trust the ESB and skip proper authorization checks at business boundaries.

### 20.2. Microservices

Typically use workload identity, mTLS/service-to-service authentication, scoped authorization, secrets managers, and network policies. Each service must verify the caller and tenant context per contract.

### 20.3. Zero Trust

Do not assume a request is safe just because it comes from an internal network or passes through an ESB/service mesh. Workload authentication, operation authorization, and auditing remain necessary at appropriate boundaries.

### 20.4. Data Minimization

Do not transmit full customer profiles or payment data across an integration bus if the consumer only needs a reference or status. Shrinking payloads reduces risk and the number of places where data must be protected or deleted.

### 20.5. Secrets and Key Lifecycle

Certificates, token signing keys, provider credentials, and secret rotation require owners, automation, and incident processes. A central secret issuance point can support governance, but must have HA and auditing.

## 21. Cross-Service Observability

A well-integrated system must track end-to-end journeys:

- Trace context/correlation IDs.
- Service name/version/environment.
- Inbound/outbound request rates.
- Error ratios by operation/dependency.
- p50/p95/p99 latency.
- Saturation: CPU, threads, connection pools, queues.
- Retry attempts, circuit states, DLQs.
- Event lag/freshness.
- Deployment/config annotations.
- SLOs and error budgets.

### 21.1. Service Maps Do Not Replace Data Lineage

A service map shows who calls whom. Data lineage shows where data is sourced, transformed, and stored. An incorrect report might stem from an ETL transformation rather than a runtime service call.

### 21.2. Correlation Through an ESB

If an ESB receives a message and emits a new request, it must propagate trace/correlation context. Otherwise, traces break at the integration layer, making it hard to identify which transformation corrupted data.

### 21.3. Golden Signals

Traffic, errors, latency, and saturation should be measured at service boundaries and integration edges. Do not sum per-service p95 latencies to estimate end-to-end p95; use traces/measurements at user-facing boundaries.

## 22. Data Consistency and Transactions

Both SOA and microservices can encounter distributed transactions.

### 22.1. Shared Transactions in Legacy SOA

Some integrated applications may use XA/distributed transactions or shared database transactions. They can be useful in specific contexts, though they create dependencies and operational complexity.

### 22.2. Microservices Typically Prefer Local Transactions + Sagas

Each service commits to its own data store; cross-service workflows use events/commands and compensation. This clarifies ownership while accepting intermediate states/eventual consistency.

### 22.3. Eventual Consistency Needs a Business Contract

For example, Payment has authorized, but the Order projection has not updated for 2 seconds. The UI should display `PAYMENT_PENDING` or verify status rather than assuming all services update simultaneously.

### 22.4. Outbox and Inbox

Outbox writes the business change and event in the same local transaction. Consumers use an inbox/dedup mechanism to handle repeated deliveries safely. This technique is valuable in microservices, and can also be used in SOA/event-driven integration.

### 22.5. Exactly-Once

Do not advertise end-to-end exactly-once without specifying scope and guarantees. Achieving reliable business outcomes typically requires at-least-once delivery + idempotent consumers + transactional state.

## 23. ESB, Broker, Event Streaming, and Service Mesh: Distinct Roles

| Component | Primary Role | Example Tasks |
| --- | --- | --- |
| ESB / integration platform | Mediation, routing, transformation, adapters | Connecting SOAP ERP with REST capabilities |
| Message broker | Message delivery and buffering | RabbitMQ/JMS-style queues |
| Event streaming platform | Durable event log, partitions, replay | Kafka-style event streams |
| API Gateway | Edge routing, auth, quotas, API lifecycle | Public REST APIs |
| Service mesh | East-west traffic policies/telemetry | mTLS, retries, traffic splitting |
| Service catalog/registry | Discovery metadata and ownership | Finding endpoints, owners, contracts |
| Schema registry | Managing schemas/versions/compatibility | Avro/Protobuf/JSON Schema contracts |
| Workflow engine | Durable process orchestration | Long-running approvals/sagas |

Tools may overlap partially in functionality, but do not lump them all together as "middleware" and ignore semantics. For instance, a broker does not automatically enforce business authorization, a service mesh does not automatically guarantee event idempotency, and a schema registry does not prove data correctness.

## 24. Common Anti-Patterns in SOA

**1. ESB becomes the brain:** business logic bloats inside the integration bus, turning service providers into passive adapters.

**2. Oversized central canonical model:** every domain must wait for a single schema to change.

**3. Shared database as API:** consumers directly query/update provider tables.

**4. Forced service reuse:** a single shared service tries to serve all use cases despite differing semantics, spawning numerous optional fields and behavior flags.

**5. Central governance becomes a queue:** every minor change must go through a central group.

**6. Point-to-point spaghetti:** each application connects directly to many others without owners or contracts.

**7. Unversioned integration flows:** changing mappings silently breaks consumers.

**8. No ownership for shared services:** many consumers, yet no one owns SLOs/capacity.

**9. Protocol-first design:** choosing SOAP/REST/ESB before understanding business capabilities and consistency.

**10. Lack of end-to-end observability:** hard to correlate traces/logs across adapters and brokers.

## 25. Common Anti-Patterns in Microservices

**1. Distributed monolith:** multiple deployables that must release simultaneously.

**2. Nano-services:** splitting helpers/CRUD too finely, increasing network hops and on-call overhead.

**3. Shared database writers:** multiple services modifying the same authoritative state.

**4. Deep synchronous call chains:** a single request depends on many services in sequence.

**5. Gateway/mesh containing business logic:** the central layer becomes a coordinator and bottleneck.

**6. Event spaghetti:** topics/events without owners, schemas, or correlation.

**7. Copy-pasted domain logic:** each service interprets discounts/payments/statuses differently.

**8. No platform golden path:** every team builds its own CI, security, and observability.

**9. No data lifecycle:** projections/caches/exports lack retention or deletion plans.

**10. Microservice count as a success metric:** evaluating architecture by process count rather than user outcomes, autonomy, and reliability.

## 26. SOA and Microservices Can Coexist

A large enterprise may have:

- An SOA/integration platform connecting ERP, CRM, and legacy systems.
- Domain services built as microservices for digital products.
- An API Gateway for partner/public APIs.
- Event streaming for publishing domain events.
- A data platform for reporting.
- Master data services for certain standardized data.

~~~text
Legacy Enterprise Systems
       │
       ▼
Integration Platform / ESB
       │
       ▼
Domain API / Event Boundary
       │
       ├──► Customer Microservices
       ├──► Order Microservices
       ├──► Payment Microservices
       └──► Fulfillment Microservices
                    │
                    ▼
               Event Platform
                    │
                    ▼
              Analytics / BI
~~~

What must be clear is **ownership boundaries**: the ESB owns mediation, domain services own business state, the platform owns shared infrastructure, and the data team owns derived datasets.

Do not let an integration layer become a bottleneck where all teams must file tickets to make any change.

## 27. When to Choose SOA-Style Integration?

An SOA/integration-oriented approach may fit when:

1. Multiple legacy applications or vendor systems must be connected.
2. The enterprise has broadly shared capabilities.
3. Protocols/data formats are highly diverse.
4. There is a need for transformation, routing, auditing, and integration orchestration.
5. Governance, compliance, and data standards require enterprise-level coordination.
6. Certain systems cannot change their deployment cadence.
7. The organization has an integration/platform team capable of operating it.
8. Incremental modernization is needed without replacing the entire landscape.

### 27.1. Example

A bank has a legacy core banking system, CRM, loan origination, mobile app, fraud engine, and reporting. An integration platform handles protocol/message translation and manages flows. New domain services can be built as microservices in areas with clear benefits.

## 28. When to Choose Microservices?

Microservices may fit when:

1. Domain boundaries are relatively clear and business capabilities have owners.
2. Multiple teams need to develop/release independently.
3. Workloads have differing scaling requirements.
4. Fault/security isolation provides tangible value.
5. Platform automation is sufficiently mature.
6. Teams can handle operations, observability, and incident response.
7. Data ownership and consistency are designed explicitly.
8. Contracts/versioning and test automation are in place.
9. The benefits of speed of change and isolation outweigh distributed systems costs.

### 28.1. Example

An e-commerce platform has highly variable traffic: Catalog search, Order, Inventory, and Notification have different workloads. Domain teams can scale/release on demand and use event-driven integration.

## 29. When Not to Move to Microservices Immediately?

Consider keeping a monolith or modular monolith when:

- The team is small and the domain is still changing rapidly.
- CI/CD, observability, secrets/IAM, or foundational on-call practices are not yet in place.
- Business logic changes together.
- Data ownership is still unclear.
- Workloads do not yet require independent scaling.
- Most requests still require shared transactions.
- Multiple services would merely wrap the same DB.
- The system lacks the capability to handle event consistency/replay.
- There is no clear reason to accept network failures.

A modular monolith with well-defined boundaries can be a valuable architectural step, and may serve as an appropriate long-term target architecture.

## 30. Comparing Organization and Team Ownership

| Aspect | Enterprise SOA Pattern | Microservices Pattern |
| --- | --- | --- |
| Service provider | May be a shared service team or domain team | Typically a stream/domain team |
| Consumer | Multiple applications/teams | Multiple services/clients |
| Integration team | May operate ESB/adapters | Platform/integration enablement |
| Release ownership | May coordinate enterprise cadences | Emphasizes team-owned releases |
| On-call | May be tiered across shared platform/service | Team owns the service and its SLOs |
| Governance | May be more centralized | Guardrails, automation, and team autonomy |
| Reuse | Shared capability is a common goal | Reuse via stable contracts, avoiding shared bottlenecks |
| Team cognitive load | Depends on governance/integration tooling | Depends on service count, dependencies, and platform maturity |

### 30.1. Team Topologies and Microservices

Stream-aligned teams can own domains/services; platform teams provide golden paths; enabling teams uplift capabilities; complicated-subsystem teams manage specialized subsystems.

This model reduces handoffs without requiring a one-to-one mapping between microservices and teams. A single team can own multiple cohesive services; a shared service can have a primary owner with clear consumer contracts.

### 30.2. SOA and Shared Capability Ownership

A Customer Master or Integration Platform can serve many teams. The owner team must operate it as an internal product with SLOs, a roadmap, API lifecycle management, capacity planning, and a support model. If it is merely a ticket queue, reuse creates a bottleneck.

## 31. Comparing Deployment and Releases

### 31.1. SOA

Services can deploy independently, though in some enterprise environments they remain constrained by:

- Release windows.
- Shared schema changes.
- Integration test cycles.
- Vendor/legacy maintenance.
- Central approvals.
- Enterprise-wide canonical contracts.

These are constraints of implementation/governance rather than inherent requirements of SOA.

### 31.2. Microservices

The goal is independent deployment:

- Per-service CI/CD.
- Backward-compatible APIs/events.
- Owner-controlled database migrations.
- Canary/blue-green deployments and rollbacks.
- Independent scaling.
- Dedicated SLOs and monitoring.

If contract changes break consumers or multiple services must release together, independence exists only on diagrams.

### 31.3. Deployment Independence Requires Compatibility

Producers should expand schemas, allow consumers to upgrade, and only then deprecate old fields. Event consumers may need to handle older events replayed days or months later. Compatibility tests and migration plans are required.

## 32. Performance and Scaling

### 32.1. SOA Shared Services

A shared Customer/Identity/Billing service may receive traffic from many applications. Needed:

- Capacity planning across total consumers.
- Per-consumer rate limits and quotas.
- Caches/read models.
- Bulkheads and tenant isolation.
- Per-operation SLOs.
- Upgrade/deploy coordination when necessary.

A shared service can become a bottleneck even with simple business logic.

### 32.2. Microservices Independent Scaling

Order workers can scale by queue lag, Catalog by search traffic, and Notification by event backlog. However, total throughput remains bounded by DBs, brokers, provider quotas, and the network.

### 32.3. Scaling Is Not Always Linear

Adding replicas can increase DB connections, cache misses, and retries. If downstream is saturated, scaling the app can worsen an outage. Measure end-to-end capacity and limit concurrency.

### 32.4. Multi-Tenancy

SOA shared services typically need quotas and fair usage across applications/tenants. Microservices also need tenant isolation, data partitioning, noisy-neighbor controls, and authorization. Neither architecture solves this automatically via service boundaries alone.

## 33. Migrating from SOA to Microservices

Do not start by replacing an ESB with Kafka or splitting every service into smaller ones. First identify **specific pain points**:

- Shared services cannot release independently?
- ESB transformations bloating with unclear ownership?
- A capability needing different scaling?
- Shared databases making schema changes risky?
- Teams waiting on a central integration team?
- Fault isolation failing to meet SLOs?
- Legacy protocols slowing product delivery?

### 33.1. Take Inventory

- Applications and service contracts.
- ESB routes/adapters/transformations.
- Service owners/consumers.
- Shared database readers/writers.
- Scheduled jobs and external partners.
- SLOs, traffic, latency, and incidents.
- Data classification, retention, and auditing.

### 33.2. Pick a Bounded Context with Clear Benefits

For example, extract Notification from an integration flow because it has distinct async workloads, retries, and provider quotas. You do not have to split Customer Master if it remains a well-governed shared capability.

### 33.3. Establish an Owner Service

- Domain model and SoR.
- API/event contracts.
- Database/schema ownership.
- CI/CD and observability.
- IAM/secrets.
- SLOs/runbooks/on-call.
- Consumer migration plan.

### 33.4. Use the Strangler Pattern

~~~text
Consumers
    │
    ▼
Routing Boundary
   ├──► Legacy SOA capability
   └──► New microservice
              │
              ▼
          New data store
~~~

Migrate operations/consumers in phases. Ensure a single authoritative writer per operation and perform reconciliation.

### 33.5. Keep the Integration Platform Where It Adds Value

An ESB/adapters can still bridge to ERPs, mainframes, or partners. Individual flows can be replaced with APIs/events once new owners and contracts exist. "Eliminating the ESB" does not need to be a standalone goal.

## 34. Migrating from a Monolith to SOA or Microservices

A monolith may need an integration layer as it expands across multiple applications, or bounded contexts may be extracted into services.

Steps:

1. Identify domains and business capabilities.
2. Map module/data dependencies.
3. Clarify ownership and SoR.
4. Modularize within the codebase first if boundaries are weak.
5. Create public interfaces/contracts.
6. Extract a capability with clear benefits.
7. Handle data migration and event/API integration.
8. Build automation/observability/on-call.
9. Measure lead time, SLOs, and operational costs.
10. Continue only when practical benefits outweigh overhead.

### 34.1. Do Not Split by CRUD Table

A new table does not automatically create a business service. Examine invariants, lifecycles, and who governs the data. One capability may span multiple tables; one legacy table may hold data for multiple contexts.

### 34.2. Do Not Split Just for a Neat Diagram

Good architecture solves real constraints. If an existing modular monolith satisfies delivery, scaling, and reliability needs, adding distributed boundaries can degrade overall quality.

## 35. Data Migration and Coexistence

While SOA and microservices coexist, you may have:

- Legacy master databases.
- New owner databases.
- CDC/outbox replication.
- Shadow reads.
- Consumer adapters.
- API facades.
- Event translation layers.

Manage:

- Single writer.
- Watermarks/checkpoints.
- Backfill/replay.
- Schema compatibility.
- Duplicate/out-of-order handling.
- Auditing and deletion propagation.
- Post-cutover rollback.

**Do not arbitrarily dual-write to two databases**; two independent commits can diverge. Choose one authoritative path and a reconcilable replication mechanism.

## 36. Moving from ESB-Centric to Event/API Integration

Some organizations want to reduce logic in the ESB and shift responsibilities back to domain services.

### 36.1. Before

~~~text
CRM ──► ESB
         ├─ validate customer
         ├─ apply billing rules
         ├─ transform order
         └─ update inventory
~~~

If the ESB contains all business rules, it is hard to identify the domain owner.

### 36.2. After

~~~text
CRM ──► Integration Adapter ──► Customer/Order APIs
                                      │
                                      ▼
                                  Domain Events
                                      │
                                      ▼
                              Billing/Inventory
~~~

The integration adapter focuses on protocol/schema mapping and legacy concerns; business rules belong to domain owners. However, if complex transformation logic is actually a business decision, move it to the proper domain rather than just relocating code.

### 36.3. Incremental Extraction

- Classify routes: protocol mediation, data transformation, business orchestration.
- Identify the owner of each rule.
- Extract business logic into domain services.
- Keep adapters for legacy protocols.
- Contract-test both old and new paths.
- Canary routing.
- Measure latency, errors, and reconciliation.
- Retire routes with no remaining consumers.

## 37. Evaluating Architecture with Measurable Criteria

Do not use microservice counts or API endpoint counts as success metrics.

### 37.1. Delivery

- Lead time from request to outcome.
- Percentage of changes requiring multi-team coordination.
- Deployment frequency and change failure rate.
- Wait time for integration/contract approvals.
- Independent rollback capability.

### 37.2. Reliability

- User-facing SLIs/SLOs.
- p95/p99 latency.
- Incident severity and recovery time.
- Retry amplification and dependency failures.
- Queue lag/freshness.
- Failure blast radius.

### 37.3. Ownership and Autonomy

- Does every service have a primary owner?
- Do teams have authority to deploy/debug/on-call?
- Are data SoRs clear?
- How many cross-domain direct DB accesses remain?
- Are contract compatibility tests running?
- Are there orphan services or unowned dependencies?

### 37.4. Cost and Complexity

- Infrastructure/runtime costs.
- Observability storage and cardinality.
- Pipeline/support toil.
- Number of technology stacks.
- Context switches and handoffs.
- Platform ticket lead time.

### 37.5. Interpret Carefully

An SOA with 20 shared services that have stable contracts, clear owners, and solid legacy integration can be highly effective. A microservices system with 80 deployables lacking autonomy can be expensive. Evaluate based on business outcomes and operational evidence.

## 38. Decision Example: Integrate an ERP or Build ERP Microservices?

A company has a vendor-managed ERP, an internal CRM, and a website. The need is to synchronize order statuses, inventory, and invoices.

**Option A:** an integration platform connecting the ERP/CRM/website via adapters, mappings, and events.

Fits when the ERP cannot be modified, protocols vary, and auditing and clear integration flows are required.

**Option B:** build Order/Inventory/Billing domain microservices and replace the ERP incrementally.

Fits when there are long-term product/scale/ownership drivers, strong domain teams, and a data migration plan.

**Option C:** hybrid.

Keep the ERP as SoR for certain finance processes; microservices own digital orders/checkout; the integration platform translates data and events.

Decisions required:

- Which data remains authoritative in the ERP?
- When is an order considered confirmed?
- Where does inventory reservation live?
- How are invoice statuses reconciled?
- If the integration platform goes offline, how are queuing/replay handled?
- Who owns the end-to-end SLO?
- Are there dual writers or race conditions?

Do not claim "we've migrated to microservices" if the ERP still decides most state and domain services are merely facades.

## 39. Decision Example: Shared Customer Capability or Multiple Customer Microservices?

An enterprise has 12 applications needing Customer data.

### 39.1. One Shared Customer Capability

Pros:

- Single place to manage profiles/master data.
- Reuse of rules and verification.
- Centralized governance/consistency.
- Fewer duplicate writers.

Cons:

- Combined traffic from many consumers.
- Can become a bottleneck.
- One change impacts many clients.
- Owner team bears a heavy support burden.

### 39.2. Multiple Context-Specific Services

Customer Identity, Billing Customer, Support Profile, and Marketing Audience can separate semantics.

Pros:

- Each domain owns its own behavior/data.
- Avoids forcing one model to serve all use cases.
- Can scale/secure independently.

Cons:

- Data replication and reconciliation.
- Complex identity linking/consent.
- Event contracts and privacy propagation.
- Hard to ensure consistent profiles if ownership is ambiguous.

### 39.3. Hybrid Option

Identity/Customer Master holds authoritative identifiers and verification; Billing, Support, and Marketing maintain context-specific projections/datasets with distinct purposes and access controls. Not every consumer needs the entire Customer profile.

## 40. Decision Example: ESB or Message Broker?

| Need | ESB / Integration Platform | Broker / Event Streaming |
| --- | --- | --- |
| Connecting legacy SOAP and REST | Very suitable with adapters/mediation | Requires additional adapters/bridges |
| Protocol transformation | Typically a core capability | Not a primary responsibility |
| Buffering and delivery queues | May support | Primary responsibility |
| Event replay/history | Product-dependent | Event streaming typically fits better |
| Fan-out to many consumers | May support | Broker/pub-sub fits well |
| Schema compatibility | Requires contract tooling | Schema registry can support |
| Long-running workflows | May support orchestration | Requires workflow engine/consumer logic |
| Business ownership | Avoid putting logic in the hub | Requires clear producer/consumer owners |

Both components can coexist. A broker does not replace all integration adapters, and an ESB does not inherently provide event sourcing or replay guarantees.

## 41. Checklist for Choosing SOA, Microservices, or Hybrid

### Organizational Context

- [ ] How many applications/legacy systems need integration?
- [ ] Are domain ownership and team boundaries clear?
- [ ] Are there platform/integration teams and on-call capabilities?
- [ ] What level of centralized governance is needed?
- [ ] Are there systems/vendors that cannot be modified?

### Product Goals

- [ ] Is the goal reusing enterprise capabilities or increasing domain autonomy?
- [ ] Do workloads have differing scaling demands?
- [ ] Is independent release cadence required?
- [ ] Does fault/security isolation deliver measurable value?
- [ ] Which SLOs matter most in user journeys?

### Data and Integration

- [ ] Is the source of truth clear for each domain?
- [ ] Do consumers need current data, events, or analytics projections?
- [ ] Where does shared database/direct SQL coupling exist?
- [ ] Is there a canonical data model, and who owns it?
- [ ] Does sync/async align with semantics?
- [ ] Are retries/idempotency/ordering/freshness designed?

### Platform and Operations

- [ ] Are CI/CD, observability, secrets, and service discovery mature enough?
- [ ] Do ESB/broker/gateway components have HA and capacity?
- [ ] Do the service catalog and contract registry have owners?
- [ ] Does cross-service incident response have runbooks/traces?
- [ ] Are backup/restore and RTO/RPO clear?

### Costs and Trade-offs

- [ ] Has the total cost of deployment boundaries been calculated?
- [ ] Does governance create approval queues?
- [ ] Does team autonomy actually increase?
- [ ] Can the problem be solved with a modular monolith or adapters instead of splitting services?
- [ ] Are migration, rollback, and post-deployment review plans in place?

## 42. Anti-Patterns When Transitioning from SOA to Microservices

**1. Splitting ESB routes into one service per route.**  
A route does not define a business boundary. It may merely increase deployment count.

**2. Keeping business logic in the ESB while claiming domains are autonomous.**  
Owner services cannot change behavior if all rules still live in the integration layer.

**3. Splitting a shared DB into multiple DBs while still cross-writing.**  
Physical separation does not fix ownership if credentials and write paths still overlap.

**4. Using events for every integration.**  
Some operations need request/response and immediate results; events add consistency and replay complexity.

**5. Creating a massive canonical schema.**  
Every domain gets locked into a single shared model that fails to reflect distinct semantics.

**6. Creating microservices without a platform.**  
Teams must build their own CI, logging, IAM, and deployment, sharply raising cognitive load.

**7. Replacing the entire ESB with an API Gateway.**  
A gateway does not inherently provide needed adapters, transformations, or workflow guarantees.

**8. Removing the ESB in a single cutover.**  
Legacy systems and partner integrations can break; migrate capability by capability or operation by operation.

**9. Splitting teams strictly by service count.**  
A single feature may span multiple teams, creating handoffs and ownership gaps.

**10. Not measuring outcomes.**  
Service count rises while lead time, SLOs, autonomy, and costs fail to improve.

## 43. Practice Exercises

### Exercise A — Architecture Classification

A company has CRM, ERP, and Billing integrated via middleware that converts XML to JSON. The Billing Service is called by 8 applications; one team manages contracts and releases monthly.

**Question:** could this be SOA?

**Hint:** it exhibits many SOA/integration-oriented traits. You cannot judge solely by middleware; examine service contracts, reuse, ownership, and governance.

### Exercise B — Microservices Classification

A system has 20 Spring Boot apps, yet all read/write a single PostgreSQL schema, must deploy together, and share credentials.

**Question:** is this a good microservices architecture?

**Hint:** there are many processes, but high data/deployment coupling; high risk of a distributed monolith. Ownership and contracts need to be clarified.

### Exercise C — ESB or API Gateway?

A mobile app calls the Order API, requiring auth, rate limiting, and path-based routing. The ERP sends SOAP messages that must be converted into domain events.

**Hint:** an API Gateway suits the mobile edge; an integration adapter/ESB suits SOAP mediation. Both can be used together.

### Exercise D — Canonical Model

Customer in CRM has a lead status; Customer in Billing has a credit status; Customer in Support has case history.

**Question:** should all of these be merged into one shared Customer schema?

**Hint:** separate semantics by bounded context, with canonical identifiers and owned shared attributes. Do not force distinct business concepts into a single enum/status.

### Exercise E — Choosing Sync or Async

Checkout needs to confirm Payment authorization; confirmation emails can be sent a few seconds later.

**Hint:** authorization needs request/response or explicit workflow status; email can be event-driven. Define idempotency and pending states.

### Exercise F — Shared Capability Bottleneck

A shared Customer service receives traffic from 15 apps; p99 latency spikes after onboarding a new consumer.

**Hint:** measure per-consumer traffic/quotas, caches/read models, capacity, workload isolation, and contracts. Do not rush to create 15 duplicate Customer services.

### Exercise G — Migrating from an ESB

An ESB currently contains discount calculation, inventory reservation, and XML transformation.

**Question:** how should this be migrated to microservices?

**Hint:** separate protocol mapping from business logic; identify domain owners, extract by capability, establish contract/data ownership, use canary routing, reconcile, and retire routes incrementally.

### Exercise H — Failure Isolation

A microservice calls through a central ESB; an ESB outage causes all checkouts to fail.

**Question:** is fault isolation achieved?

**Hint:** not sufficiently. Evaluate ESB HA/capacity, alternate routing, async buffering, and whether the central dependency truly belongs on the critical path.

### Exercise I — Choosing a Modular Monolith

A startup has 5 engineers, the checkout domain changes weekly, and there is no observability platform yet.

**Hint:** a modular monolith with clear domain boundaries may fit well. Extract services once autonomy/scaling/isolation brings real value and the team can operate them.

### Exercise J — Hybrid Enterprise

The ERP remains the SoR for invoices, an Order microservice owns the checkout lifecycle, an ESB connects the ERP, and a broker publishes events for analytics.

**Question:** is this contradictory?

**Hint:** no. SOA integration and microservices can coexist if ownership, contracts, consistency, and incident responsibilities are clear.

## 44. Runbook: Evaluating a New Integration Path

1. Identify the business capability and user journey to integrate.
2. Document producer, consumer, owner, and data authority.
3. Choose sync request/response, message, event, CDC, or batch based on semantics.
4. Define the contract, schema/version, and compatibility.
5. Specify authn/authz, tenant scope, data classification, and auditing.
6. Set timeouts/deadlines/retries/idempotency/ordering.
7. Define fallbacks, DLQs, replay, and reconciliation.
8. Measure latency/errors/traffic/lag and SLOs.
9. Design load tests/failure tests.
10. Add to the service catalog, runbook, and ownership map.
11. Review blast radius and shared dependencies.
12. Monitor post-release and notify contract consumers.

## 45. Runbook: An Integration Layer Becomes a Bottleneck

**Step 1 — Confirm user impact:** SLIs, error budgets, affected journeys, and duration.

**Step 2 — Break down latency by hop:** caller, integration layer, adapter, provider.

**Step 3 — Check saturation:** CPU, queues, threads, connection pools, network, and rate limits.

**Step 4 — Identify error type:** routing, transformation, auth, provider timeout, schema mismatch, or capacity.

**Step 5 — Inspect change events:** route/config/schema/credential/deploy changes near the incident.

**Step 6 — Mitigate impact:** rate limits, retry budgets, routing/failover, or queue buffering per contract.

**Step 7 — Check downstream:** ensure mitigations do not shift overload onto providers or databases.

**Step 8 — Recover:** verify user SLIs, queue lag, DLQs, and business outcomes.

**Step 9 — Improve:** extract misplaced business logic, scale adapters, reduce synchronous hops, or establish proper owner APIs/events.

Do not automatically bypass an integration layer if it enforces mandatory security/validation.

## 46. Summary

Both SOA and microservices organize systems around service contracts, yet they typically address different problems. **SOA** generally focuses on integrating applications and business capabilities across an enterprise, whereas **microservices** emphasize bounded-context services that can be developed, deployed, scaled, and operated with high autonomy.

The difference does not come down to a single protocol or piece of middleware. An ESB can be valuable for legacy integration; an API Gateway manages edge traffic; brokers/event streaming support asynchronous flows; a service mesh governs east-west traffic; and domain services hold business rules and authoritative data. These components can coexist when ownership and contracts are clear.

When choosing, evaluate **business goals, domain boundaries, data ownership, team autonomy, governance, integration complexity, platform maturity, reliability, and total operational cost**. A hybrid architecture or modular monolith may be the right choice across many stages. Do not increase microservice counts merely to satisfy an architectural label; choose boundaries that enable safe change, reduce meaningful coupling, and meet user SLOs.
