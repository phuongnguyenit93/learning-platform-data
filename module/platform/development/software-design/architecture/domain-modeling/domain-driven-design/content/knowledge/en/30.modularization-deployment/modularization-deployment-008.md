# Reviewing Team Ownership Alongside Deployment Boundaries

In Domain-Driven Design (DDD), a Bounded Context defines the scope within which a business model and language have consistent meaning. Yet a domain boundary only delivers lasting value when the organization also knows who is responsible for developing, changing, and operating the software inside that boundary. If multiple teams edit the same context without a clear owner, or one team must ask several other teams for permission on every release, technical boundaries may exist on diagrams without working in practice.

Reviewing team ownership alongside deployment boundaries means checking alignment among four elements: **business responsibility, model and code ownership, change decision authority, and operational accountability when the software runs**. The goal is not to force every team to own exactly one microservice. The goal is for one team to carry clear accountability for a part of the domain, evolve it through controlled contracts, and release at a cadence matching its needs.

A Bounded Context can be deployed inside a modular monolith or as a separate service. One team can own one or more related contexts. The decision to split deployment should rest on needs around independent releases, load, reliability, security, and operations, while accounting for the distributed costs it creates.

## 1. Four types of boundaries to distinguish

When discussing ownership and deployment, teams often conflate module, context, team, and service. They are related yet not synonymous.

| Concept | Question it answers | Example |
|---|---|---|
| Bounded Context | Which model and language apply within this scope? | Sales, Inventory, Shipping |
| Code module | How are code and dependencies organized and restricted? | `sales`, `inventory`, `shipping` in one repository |
| Team ownership boundary | Which team is responsible for roadmap, code, changes, and operations? | Commerce team owns the Sales context |
| Deployment boundary | Which components are built, released, scaled, and rolled back as one unit? | `sales-service`, `inventory-service` |

Boundaries can coincide, though they do not have to. One team can own two related contexts; two teams can contribute to one modular monolith while each owns its own module; one context can be deployed as multiple processes for scaling or isolation needs.

### 1.1. A Bounded Context is not automatically a microservice

A Bounded Context is a business model boundary. A microservice is a distributed deployment choice. Deploying a context as a separate service does not automatically prove its model is sound. Conversely, a context inside a modular monolith can still have a clear model, internal API, and ownership.

Do not split processes just because a Context Map diagram has a connecting line. First define responsibilities and contracts. Only afterward decide whether separate processes, databases, or release schedules are needed.

### 1.2. A team boundary is not a package boundary

Packages can restrict compiler access, yet they do not tell who prioritizes changes, who goes on call when production breaks, or who works with domain experts. A team boundary must be reflected in decision authority, backlog, documentation ownership, reviews, and operations.

### 1.3. A deployment boundary is not an ownership boundary

A service can be deployed independently while still relying on another team to alter schemas, update contracts, or handle incidents. In that case, the deployment boundary looks technically independent without being organizationally independent.

## 2. What does ownership mean in DDD?

Owning a context or module is not merely having commit rights to a directory. It is accountability for keeping the model accurate and the software usable throughout its lifecycle.

An owning team should know:

- Which domain experts and stakeholders validate the rules.
- Which terminology and models the team is responsible for maintaining.
- Which Aggregates, policies, and invariants belong to the context.
- Which APIs, events, and data contracts the team publishes.
- Which consumers depend on those contracts.
- Who decides on changes, versions, and when old contracts are retired.
- Who builds, tests, deploys, monitors, and handles incidents.
- Whether the team has authority to make necessary changes without waiting on another team for work within its scope.

### 2.1. Ownership includes end-to-end accountability

A useful ownership model has the team accountable from understanding needs to running changes safely in production:

1. Clarify requirements with domain experts.
2. Decide whether a change belongs to its context.
3. Update models, code, tests, and contracts.
4. Release and observe post-deployment behavior.
5. Fix bugs, handle incidents, and update documentation.

If a team only writes code and hands it off to an operations group lacking domain context, feedback on design and production behavior slows down. Operational duties can still be supported by a platform/SRE team; what matters is clear product ownership and coordination paths.

### 2.2. Ownership does not mean unilateral authority over every decision

An owning team still coordinates with Security, Data, Platform, Compliance, or upstream/downstream contexts. The owner holds decision authority within an agreed scope and is responsible for communicating external impacts. Decisions with cross-organizational impact need explicit review mechanisms rather than vague veto power.

## 3. Context Maps as input for reviewing team ownership

A Context Map describes relationships between Bounded Contexts, such as Customer-Supplier, Conformist, Anti-Corruption Layer, or Published Language. When reviewing ownership, add questions about who is accountable at each junction.

Example:

```mermaid
flowchart LR
    SALES[Sales Context\nCommerce Team]
    INVENTORY[Inventory Context\nSupply Team]
    PAYMENT[Payment Context\nMoney Movement Team]
    SHIPPING[Shipping Context\nFulfillment Team]

    SALES -->|ReserveStock contract| INVENTORY
    SALES -->|AuthorizePayment contract| PAYMENT
    SALES -->|OrderConfirmed event| SHIPPING
```

The diagram should further clarify:

- Which team owns the contract on the producer side?
- Which team owns the adapter/ACL on the consumer side?
- Who coordinates when schemas or semantics change?
- Who monitors integration failures and handles retries/DLQs?
- When a cross-context workflow fails, who owns the end-to-end workflow?

### 3.1. A dependency needs owners on both ends

The producer owns published semantics and capabilities. The consumer owns how the contract is translated into its own model. For instance, Inventory publishes `ReserveStock`; Sales decides when to call it and how to handle the outcome in checkout. Inventory should not decide Order status, and Sales should not update stock directly.

### 3.2. Contract ownership must be explicit

For every API or integration event, specify:

- Producer and consumers.
- Owner of schema and semantics.
- Compatibility and versioning rules.
- Support window for old versions.
- How breaking changes are communicated.
- How contracts are tested and production errors handled.

Avoid leaving an event schema as "shared property" with no decision maker. If multiple teams co-manage a contract, designate a contract owner or a time-bounded joint decision process.

## 4. Team boundaries should align with value streams and domain ownership

A helpful way to organize is giving teams clear accountability over a value stream or a slice of the domain they can evolve continuously. In Team Topologies, commonly discussed team types include:

- **Stream-aligned team:** focused on a value stream or set of user needs, owning the ability to deliver changes to production.
- **Platform team:** provides internal platforms such as CI/CD, observability, runtimes, or developer tooling as services to other teams.
- **Complicated-subsystem team:** owns a subsystem requiring deep specialist expertise, such as algorithmic optimization or specialized technical processing.
- **Enabling team:** helps other teams adopt new skills or practices, usually through targeted support and capability transfer.

These team types are guidelines for designing interactions, not mandatory labels for every organization. One team may cover multiple roles when small.

### 4.1. Stream-aligned teams and Bounded Contexts

A stream-aligned team can own one Bounded Context or a tightly related group of contexts. This works well when the team has enough domain knowledge and decision authority to handle most changes along the value stream.

For example, the Commerce team owns the Sales context, including checkout, order lifecycle, and sales policies. When stock is needed, the team calls the Inventory API. The team does not need permission to edit Inventory aggregates directly.

### 4.2. One team owning multiple contexts can make sense

Early on, a small team may own both Sales and Checkout contexts if they share a roadmap and do not yet need separate capacity. That does not mean the two contexts must merge their models. Keeping clean module boundaries allows the organization to split ownership later if load, specialization, or rates of change diverge.

### 4.3. Multiple teams in one context is a signal to review

Multiple teams editing one context may be necessary during transitions or when a domain is large. Yet if this persists, investigate:

- Does the context actually contain multiple distinct subdomains or capabilities?
- Can ownership be divided by module/use case without breaking invariants?
- Is there one owning team responsible for the overall model and contracts?
- Do teams frequently wait on each other to make changes or deploy?
- Are duplicate decisions or rules implemented in multiple places?

Do not split a context just to make the team chart look tidy. Split only when language, rules, data ownership, and lifecycle boundaries are sufficiently clear.

## 5. Conway's Law and alignment between organization and architecture

Conway's Law observes that organizational communication structures tend to be reflected in the system architectures those organizations produce. If three teams must coordinate tightly to complete every change, the architecture typically develops heavy dependencies among those three parts.

This does not mean changing an org chart automatically improves the architecture. Still, when one team must constantly ask another team for changes, inspect whether domain boundaries, APIs, or decision authority are misaligned.

### 5.1. Example mismatch between teams and architecture

Suppose:

- Team A only writes controllers.
- Team B owns all domain logic.
- Team C owns the database schema.
- Team D handles production deployments.

A minor change like adding an order status may require four teams. No single team can deliver a complete change to production. This is a technical-layer team organization, which tends to create handoffs and queues.

An alternative is organizing teams around capabilities or value streams, owning vertical slices from API through domain and persistence within their boundaries. A platform team provides self-service CI/CD and shared infrastructure.

### 5.2. Not every cross-team dependency is bad

Payment may need to coordinate with Security or Finance due to regulatory constraints. A complicated subsystem may require dedicated specialists. The issue is frequency and nature of coordination: are dependencies expressed via explicit contracts and processes, or does every change require a meeting and open-ended approval?

## 6. Which criteria should decide deployment boundaries?

A deployment boundary defines the unit of build, release, scale, and rollback. A module should be split into a separate process when independence or isolation benefits exceed distributed costs.

Key criteria:

| Criterion | Questions to answer |
|---|---|
| Rate of change | Does this part need frequent releases on a different cadence from the rest? |
| Autonomy | Can the owning team build, test, deploy, and roll back without waiting on other teams? |
| Scale | Is the load distinct enough to justify independent scaling? |
| Reliability | Does it need separate fault isolation or distinct SLOs? |
| Security/compliance | Are there separate data, network, or operational isolation requirements? |
| Technology | Is there a genuine need for a distinct runtime or technology stack? |
| Data ownership | Can data and transactions be managed inside a dedicated boundary? |
| Integration cost | Can contracts, network failures, retries, and observability be operated effectively? |
| Team capacity | Does the team have capacity for on-call and operating a new service? |

Do not split a service simply because a module has many classes or because someone wants to use a new technology. Class count is not a deployment criterion.

### 6.1. Split when independent releases are needed

If Shipping changes carrier assignment rules frequently while Sales changes infrequently, separate deployment can reduce coordination. However, Shipping needs stable contracts with Sales and must stay compatible with producers/consumers during rollouts.

### 6.2. Split when separate scaling or isolation is needed

Inventory may have heavy read loads and latency requirements different from Sales. Splitting processes can help scale or contain incidents. Yet it also introduces network calls, timeouts, retries, caching, and consistency concerns. Compare against read replicas, projections, or module optimizations before splitting.

### 6.3. Do not split yet if transactions and changes remain tightly coupled

If two parts always update together in one transaction and release on the same cadence, extracting a service can complicate workflows without delivering autonomy. Keeping a shared deployment while preserving module boundaries can be the better option.

## 7. A modular monolith is a serious deployment choice

A modular monolith keeps multiple modules inside one process/deployment while controlling dependencies and ownership. This is not a stopgap architecture if boundaries are well designed and enforced.

```text
Application deployment
├── sales module
│   ├── api
│   ├── application
│   ├── domain
│   └── infrastructure
├── inventory module
│   ├── api
│   ├── application
│   ├── domain
│   └── infrastructure
└── payment module
    ├── api
    ├── application
    ├── domain
    └── infrastructure
```

Each module can have an owning team, internal API, and clear schema ownership even when released in one artifact. If a module later needs separate deployment, the team can extract adapters and runtime boundaries when justified.

### 7.1. Avoid uncontrolled shared database access

Modules can use the same database server while preserving schema/table ownership. Sales should not update Inventory tables directly. When cross-module queries are needed, use APIs, projections, or read models with clear owners and freshness contracts.

### 7.2. A shared build does not mean unrestricted dependencies

A single build artifact can still enforce its dependency graph. You can use the Java Module System, Gradle subprojects, or architecture tests to block modules from importing each other's internal packages.

### 7.3. Shared deployment requires shared release responsibility

If all modules release in one artifact, one team may own the release pipeline. Still, each owning team must validate its module's changes and preserve compatibility with other modules. A shared release must not blur ownership.

## 8. Microservices change a team's responsibilities

When a module is extracted into a service, the owning team must handle concerns that direct method calls previously lacked:

- Network latency, timeouts, and connection failures.
- Service-to-service authentication and authorization at API boundaries.
- Retries, idempotency, and duplicate messages.
- Versioning and backward/forward compatibility.
- Cross-service observability.
- Dedicated data migrations and backup/restore.
- Deployment, rollback, capacity, and incident response.
- Cloud costs, secrets, certificates, and network policies.

A new service is not just another repository. It is another unit that must be operated.

### 8.1. Service ownership must include production readiness

Before extracting a service, determine:

- Which team is on-call when the service fails?
- Which SLOs and alerts apply?
- Who has permission to deploy and roll back?
- Who is responsible for database backups and restore drills?
- How are logs, metrics, traces, and correlation IDs standardized?
- Who handles security patches and dependency updates?
- Where are infrastructure costs tracked?

If answers are missing, the service does not yet have complete operational ownership.

### 8.2. Platform teams should provide paved paths

A platform team can provide service templates, pipelines, logging, metrics, tracing, secret management, and a deployment platform. This lets stream-aligned teams own services without rebuilding the entire infrastructure from scratch.

Platform should not become a team that performs every deploy manually on behalf of product teams. The goal is providing self-service capabilities with guardrails and support when needed.

## 9. Data ownership is part of the deployment boundary

A service deployed independently while multiple services write to the same table will struggle to evolve independently. Schema changes may force teams into synchronized coordination.

### 9.1. One authoritative source for domain data

Example:

| Data | Owner | What consumers may keep |
|---|---|---|
| Order lifecycle | Sales | Order summary/projection |
| Available stock and reservations | Inventory | Availability view with update timestamp |
| Payment authorization/capture/refund | Payment | Payment status projection |
| Shipment and delivery progress | Shipping | Delivery status projection |

Consumers can store copies for fast reads, yet they must not treat those copies as the place to modify source data. Changes must go back to the owner via published commands or contracts.

### 9.2. Shared databases create hidden coupling

If Sales queries the `inventory.reservation` table directly, a column or constraint change in Inventory can break Sales with no API contract warning. Even when sharing a database in a modular monolith, enforce schema ownership and inspect cross-schema queries.

### 9.3. Splitting databases requires planned migration

When moving from a shared database to separate databases, examine:

- Which data belongs to which owner?
- Which consumers are reading tables directly?
- Is there duplicated data with unclear sources of truth?
- How will data stay synchronized during the transition?
- How will old and new writes be handled?
- When can access to the old schema be retired?

Do not split databases before knowing exact read/write flows and ownership.

## 10. Team APIs and modes of collaboration

Team boundaries need suitable modes of interaction. Three common interaction modes can be used:

- **Collaboration:** two teams work closely for a period to explore or adjust an unstable boundary.
- **X-as-a-Service:** one team provides an API, platform, or capability for other teams to consume with low coordination.
- **Facilitating:** one team helps another team learn skills or adopt technology, then tapers off dependency.

Do not let every relationship turn into continuous collaboration. If two teams must meet and synchronize every minor change, check whether contracts can stabilize and shift to X-as-a-Service.

### 10.1. What should a Team API publish?

A Team API is more than Swagger or an endpoint list. It can include:

- Supported capabilities and use cases.
- Contracts, schemas, and semantics.
- SLOs, load limits, and availability.
- Authentication methods and usage permissions.
- Versioning/deprecation policies.
- Support channels and incident escalation paths.
- Example documentation and test environments.
- Roadmaps or change notices affecting consumers.

### 10.2. Do not turn every request into a ticket waiting on the provider

If a consumer needs a new field or behavior, the provider should have a transparent intake and prioritization process. For minor needs, extension points or flexible contracts can help. For changes within the provider's domain, the provider retains responsibility for semantics.

Consumers should not fork code or access internal databases to bypass process; providers should not become bottlenecks for changes outside their ownership.

## 11. Responsibility and decision authority matrices

RACI or a simple responsibility matrix helps avoid the situation where "everyone is responsible so nobody is accountable".

Illustrative example:

| Activity | Context owner team | Consumer team | Platform team | Security/Compliance |
|---|---|---|---|---|
| Define domain rules | Responsible/Accountable | Consulted | Informed | Consulted as needed |
| Design public contract | Accountable | Consulted | Informed | Consulted as needed |
| Consumer-side adapter | Consulted | Responsible/Accountable | Informed | Informed |
| Runtime platform | Consulted | Consulted | Responsible/Accountable | Consulted |
| Service SLOs and alerts | Responsible/Accountable | Informed | Consulted | Informed |
| Security controls | Responsible per service | Responsible per consumer | Consulted | Policy owner/Consulted |
| Breaking changes | Accountable producer | Responsible updating consumer | Informed | Consulted if constrained |

RACI is merely a discussion tool. Adapt it to your organizational structure; never use the table to add approval layers to every commit.

## 12. Reviewing ownership through an example

Suppose a commerce platform has four contexts: Sales, Inventory, Payment, and Shipping. The organization currently has three teams:

- Commerce team: checkout and order.
- Operations team: inventory and fulfillment.
- Finance team: payment and refunds.

### 12.1. Current issues

The Commerce team must file tickets for Operations to change reservation rules. Operations needs Finance to update payment status mappings. On every release, a release coordinator must wait on all three teams. Teams also read shared tables to minimize API count.

Signs:

- Ownership of reservations and shipments is not cleanly separated.
- Payment status is interpreted in multiple places.
- Shared database causes schema changes to have hidden impacts.
- Releases depend on multiple teams' schedules.
- It is unclear who acts when an order is confirmed but no shipment was created.

### 12.2. Reviewing by domain

The group clarifies:

- Sales owns Order status and commitments.
- Inventory owns stock and reservations.
- Payment owns authorization, capture, and refunds.
- Shipping owns shipments and delivery progress.

The Operations team may continue owning Inventory and Shipping if both share a value stream and operational capacity. Nevertheless, they remain two contexts with distinct models and contracts. If rules, load, or roadmaps diverge significantly, splitting ownership can be considered once evidence warrants it.

### 12.3. Reviewing by deployment

If modules still share transactions and release cadence, keeping a modular monolith may fit well. The team still enforces schema ownership and internal APIs.

If Payment needs security isolation, separate SLOs, and independent releases, Payment can be extracted as a service. That requires API/event contracts, idempotency, timeout handling, database ownership, and clear on-call.

Shipping should only be extracted when it needs independent scaling, releases, or reliability; do not split simply because the context name differs from Inventory.

### 12.4. Ownership of cross-context workflows

Order fulfillment is a workflow spanning Sales, Inventory, Payment, and Shipping. No single context owns all data of the others. Sales may own the checkout experience and order process manager, while each context still confirms results for its own data.

When the workflow fails, the process owner coordinates retries/compensation; each context owner executes commands and protects its own invariants. Workflow responsibility and data ownership must be distinguished.

## 13. Reviewing ownership when the organization changes

Teams can rename, merge, split, or shift priorities. When that happens, ownership must be handed over deliberately.

A handover should cover:

- Domain glossary and key modeling decisions.
- Context Map, dependencies, and contract consumers.
- Module/package ownership and build/deploy pipelines.
- Data ownership, migrations, backups, and retention.
- SLOs, dashboards, alerts, runbooks, and incident history.
- Known risks, technical backlog, and in-flight changes.
- Production access, secrets, and approval workflows.
- Contacts for domain experts and stakeholders.

Do not just transfer repository access or edit CODEOWNERS and treat ownership as complete. The new team needs sufficient context and authority to actually be accountable.

### 13.1. Avoid ambiguous ownership after splitting a team

When splitting one team into two, decide who owns models, contracts, data, and incidents for each part. If a module still requires both teams to decide every change together, the split may not have produced useful boundaries.

### 13.2. Avoid "shared ownership" without governance

Shared ownership may be necessary for a shared kernel or common platform, yet it requires a change process, a coordinator, and compatibility principles. Without those, shared ownership easily turns into disputes or delays.

## 14. Signals that boundaries are misaligned

No single metric proves a team boundary is good or bad. Monitor a set of signals:

| Signal | What it may indicate | Question to investigate |
|---|---|---|
| Multiple teams edit one module | Unclear ownership or domain boundary | Which capabilities can be separated? |
| Small change requires many teams | Coupling or fragmented decision authority | Are contracts stable and capable enough? |
| Releases wait on multiple groups | Deployment boundary mismatches ownership | Can modules deploy independently or reduce release coupling? |
| Incidents bounce between teams | Unclear service ownership and runbooks | Who owns end-to-end accountability? |
| Consumers access provider DB | API fails to meet needs or boundary bypassed | Are proper query contracts/projections available? |
| Frequent breaking changes | Contract evolution lacks process | Are versioning/deprecation policies in place? |
| One team owns too many services | Excessive cognitive load or on-call burden | Can service count be reduced or ownership split? |
| Platform team deploys manually for all | Platform lacks self-service | Which templates/automation/guardrails are needed? |

Metrics such as lead time, deployment frequency, change failure rate, and time to restore offer extra perspective, though they must be read alongside product context, risk, and change type. Never use metrics to rank teams while ignoring systemic causes.

## 15. When should team boundaries be adjusted?

### 15.1. Adjustment may be needed when

- A team lacks authority to change most components required for its owned capability.
- Multiple teams continually edit the same model or database schema.
- One team maintains many unrelated contexts and cognitive load exceeds capacity.
- Cross-context contracts lack owners or change processes.
- Incidents lack clear accountability.
- Release coupling forces small changes to wait on many teams.
- A team is handed a service without operational capability or authority.

### 15.2. Do not adjust solely because

- The org chart does not map one-to-one with the Bounded Context diagram.
- A module has many packages or classes.
- A context has not yet been split into a microservice.
- Occasional changes need cross-team coordination while contracts and processes remain effective.
- An organizational pattern is trending at another company.

Good boundaries serve value flow and adaptability. Do not optimize for diagram symmetry.

## 16. Process for reviewing ownership and deployment boundaries

A review session can proceed in order:

1. **Identify capabilities and Bounded Contexts.** Record goals, language, models, and key invariants.
2. **Identify current owners.** Who manages roadmap, code, contracts, data, and production?
3. **Draw the Context Map.** Add producers, consumers, ACLs, and contract owners.
4. **Draw the dependency/deployment map.** Identify modules, processes, databases, release units, and runtime dependencies.
5. **Trace a real change.** Pick a recent change and count how many teams/modules were needed to complete it.
6. **Trace an incident.** Check who detected, diagnosed, decided, and recovered.
7. **Assess team capacity.** Examine cognitive load, domain knowledge, on-call, and autonomy.
8. **Spot mismatches.** Compare domain ownership against code, data, contract, and deployment ownership.
9. **Propose the smallest adjustment.** Fix an API, transfer ownership, split a module, or split deployment; do not default to microservices.
10. **Record decisions and review dates.** Set observable success criteria.

## 17. Example ownership and deployment map

A summary table might look like:

| Context | Owning team | Module | Deployment | Data owner | Key contracts |
|---|---|---|---|---|---|
| Sales | Commerce | `sales` | Modular monolith | Order schema | `PlaceOrder`, `OrderPlaced` |
| Inventory | Supply | `inventory` | Modular monolith | Stock/reservation schema | `ReserveStock`, `StockReserved` |
| Payment | Money Movement | `payment` | Separate service | Payment database | `AuthorizePayment`, `PaymentAuthorized` |
| Shipping | Fulfillment | `shipping` | Modular monolith | Shipment schema | `CreateShipment`, `ShipmentCreated` |

This example shows deployment does not need to match contexts identically. Payment can be split for isolation and compliance; the remaining contexts can share a deployment while preserving distinct owners and contracts.

## 18. Common mistakes

**Equating Bounded Context with microservice.** Model boundaries do not have to be separate processes. Split services when deployment or operational reasons exist.

**Equating a team with a single service.** One team can own multiple services or a modular monolith; service count is not a measure of ownership.

**Owning code without owning production.** A team without dashboards, deployment rights, or incident accountability struggles to take end-to-end responsibility.

**Splitting teams by technical layers.** Controller, database, and UI teams create handoffs for vertical use-case changes.

**Splitting contexts just to balance service counts.** Contexts must rest on language, rules, and data ownership, not org charts.

**Allowing shared database access for short-term speed.** This creates hidden dependencies and makes schema evolution difficult for the data owner.

**Having no owner for contracts.** Producers and consumers can blame one another when semantics shift. Assign owners and compatibility policies.

**Extracting services without on-call or SLOs.** A new deployment unit adds operational duties; ensure real capacity exists to maintain it.

**Letting the platform team become a ticket queue.** If every deployment and infrastructure change requires manual platform execution, the platform lacks sufficient self-service.

**Using RACI to add approval layers.** Responsibility matrices should clarify decision authority, not turn every change into an approval chain.

**Failing to hand over domain context.** Transferring a repository without glossaries, decision records, and incident knowledge leaves the new team owning it on paper only.

**Measuring teams by commit or service count.** Those numbers do not reflect value, complexity, or resilience.

## 19. Evaluation checklist

Before confirming team ownership and deployment boundaries, check:

- Are Bounded Contexts and business responsibilities clearly described?
- Does the owning team have appropriate domain knowledge and decision authority?
- Does ownership cover code, contracts, data, releases, and production?
- Are consumers and producers identified for every contract?
- Who is responsible for ACLs and mappings on the consumer side?
- Do module dependencies reflect ownership or bypass boundaries?
- Does data/schema have one authoritative owner?
- Is there any direct access to another module's database?
- Do deployment boundaries have release, scale, reliability, security, or technology reasons?
- Does a new service have SLOs, dashboards, alerts, backups, runbooks, and on-call?
- Does the team have enough cognitive capacity to own its assigned components?
- Does the platform offer appropriate self-service and guardrails?
- Does cross-team collaboration have clear goals and time bounds?
- Do cross-context incidents and workflows have clear coordinators alongside data owners?
- Are team splits or merges grounded in evidence from changes and operations?
- Do handovers include glossaries, contracts, decision records, and production knowledge?

## 20. Self-check questions

1. Distinguish Bounded Context, code module, team ownership boundary, and deployment boundary.
2. Why does a Bounded Context not automatically need to become a microservice?
3. Which responsibilities are included in end-to-end ownership?
4. How does a Context Map help review team ownership and contract ownership?
5. What does Conway's Law suggest when many teams must coordinate for a small change?
6. Which criteria can justify splitting deployment?
7. Why can a modular monolith still support independent ownership?
8. How are data ownership and deployment boundaries related?
9. Distinguish collaboration, X-as-a-Service, and facilitating in team interactions.
10. When a workflow spanning multiple contexts fails, how do the process owner's and data owner's responsibilities differ?
11. What signals indicate a team has excessive cognitive load or on-call burden?
12. What information must be transferred when ownership shifts between teams?

## Conclusion

Reviewing team ownership alongside deployment boundaries means checking whether business responsibilities, models, code, contracts, data, and production sit inside clear boundaries. Bounded Contexts define where a language and set of rules hold; team ownership identifies who maintains and evolves the model; deployment boundaries define the unit of release and operations. These three boundaries should support each other without needing a rigid one-to-one match. A modular monolith can sustain strong ownership if dependencies and data access are controlled; microservices only pay off when teams have adequate autonomy and operational capacity. Use Context Maps, change histories, incidents, and coordination costs as evidence to adjust boundaries, and explicitly document owners, contracts, and production accountability for every part.
