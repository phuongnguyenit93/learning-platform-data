# Recording Assumptions and Unobserved Dependencies

Impact analysis is reliable only when the team understands both what has been verified and what is still merely assumed. A diagram may display clear function calls and interfaces yet still miss dependencies created at runtime, shared data, environment configurations, job schedules, or external system behaviors. Treating the unknown as nonexistent leads teams to underestimate change scope.

In loose-coupling component design, recording assumptions and unobserved dependencies clarifies the boundaries of current knowledge. Teams can determine what needs verification before editing code, pick the right tests, and prevent a minor change from causing failures in unexpected places.

This lesson focuses on four tasks:

1. Distinguishing verified facts, assumptions, and unobserved dependencies.
2. Finding hidden dependencies across code, data, configuration, runtime, and operations.
3. Recording evidence, confidence levels, impact if wrong, and verification methods.
4. Using an assumption register to update dependency maps and plan tests.

## 1. Distinguishing What Is Known From What Is Assumed

### 1.1. Verified Facts

Information counts as verified when backed by evidence matching the type of relationship being described. Examples:

- Source code shows **OrderService** invokes the **Inventory** interface.
- Deployment configuration explicitly registers **InventoryAdapter** as the implementation of that interface.
- SQL queries or access permissions show a service reads the **inventory_reservations** table.
- Integration tests prove the adapter writes data to a test database.
- Runtime traces show a request passing through the order API and calling the inventory service.

Every evidence type has limits. Static code can show a potential call without proving that branch always executes. A trace reflects only observed requests. Passing tests confirm tested cases, not automatically all operational scenarios.

### 1.2. Assumptions

An **assumption** is something the team temporarily treats as true to proceed with analysis or design, without strong enough evidence to confirm it.

Examples:

- The **reserveStock** operation is idempotent when the same request is resent.
- Only the Inventory service is permitted to write to the inventory table.
- The **OrderCreated** event is always emitted after the order has been persisted successfully.
- Caches refresh quickly enough after inventory changes.
- The payment provider maintains compatibility with the API version currently used by the system.

Assumptions are not necessarily wrong. The problem lies in failing to record them, causing readers of the architecture map to mistake an unverified belief for fact.

### 1.3. Unobserved Dependencies

An **unobserved dependency** is a relationship likely to exist that has not yet been found, confirmed, or represented in the current model.

For example, **PlaceOrder** source code references only the **Inventory** interface, yet the implementation is chosen from configuration at startup. Without inspecting the composition root or environment config, we do not know which adapter is actually used.

Other cases include:

- A scheduled job reading the same CSV file a service modifies.
- A report running directly on a data table owned by a service.
- A module loading plugins by class name from configuration.
- A worker consuming messages from a topic while the topic and schema are omitted from diagrams.
- Another process using the same cache keys or environment variables.
- A manual operational step required after every migration.

Not finding a relationship in source code does not prove it does not exist. The dependency may live in configuration, infrastructure, data, or a system outside the repository currently inspected.

### 1.4. Comparison Table

| Status | Meaning | How to record |
|---|---|---|
| Verified | Direct, appropriate evidence exists | Record source, timestamp, and scope of evidence |
| Assumed | Temporarily believed true without sufficient verification | Record conditions, rationale, impact if wrong |
| Unobserved | Relationship likely exists but not yet found or confirmed | Record area needing investigation and how to seek evidence |
| Refuted | Checked within a defined scope with evidence showing relationship does not exist there | Record inspection scope; avoid claiming broader than evidence |

Use the status **unknown** when information is insufficient. Do not convert it into **no dependency** merely because no evidence was found.

## 2. Why Are Hidden Dependencies Easily Missed?

### 2.1. Dependencies Created at Runtime

A module may not directly import an implementation, instead receiving it from a dependency injection container, service locator, reflection, or plugin loader.

Example:

~~~ts
const adapterName = config.get("INVENTORY_ADAPTER");
const inventory = pluginRegistry.resolve<Inventory>(adapterName);

const placeOrder = new PlaceOrder(inventory, orderRepository);
~~~

Reading **PlaceOrder** alone shows only the **Inventory** contract. Knowing the actual implementation requires checking config and the registry. If one environment uses **SqlInventory** while another uses **RemoteInventory**, change blast radius can differ.

### 2.2. Dependencies via Shared Data

Two components may never call each other yet still depend on the same data structure:

- Multiple services read or write the same table.
- A reporting job directly queries a business service's database.
- Another process reads files produced by the application.
- Multiple components share cache keys or naming conventions.
- A dashboard or operational script relies on internal data fields.

These relationships are hard to detect if building graphs solely from import statements and function calls.

### 2.3. Dependencies via Configuration and Environment

Environment variables, config files, secret references, service addresses, feature flags, and access permissions can determine which components connect or which behaviors activate.

For instance, **PAYMENT_ENDPOINT** determines which provider an adapter calls; **ENABLE_ASYNC_ORDER_EVENTS** determines whether events emit via broker or process synchronously. Changing variable names, defaults, or config-reading logic can yield different behaviors across deployment environments.

When documenting configurations, record only key names and intended purpose. Never put secret values, tokens, or credentials into the register.

### 2.4. Dependencies via Events and Protocols

Producers and consumers typically have no direct calls to one another. They still depend on:

- Topic names, queues, or event types.
- Message schemas and compatibility rules.
- Partition keys, message ordering, and retry rules.
- Dead-letter queues and failed-message handling workflows.
- Versioning rules and message retention windows.

A schema change can prevent old consumers from reading new messages even when producer code makes zero reference to consumers.

### 2.5. Temporal and Operational Dependencies

Some dependencies surface only when considering timing and procedures:

- Workers must start only after database migrations finish.
- Caches must be warmed before APIs accept requests.
- A cron job must run after input files are generated.
- Two services must upgrade together due to a backward-incompatible schema.
- Operators must grant permissions or run a sync step post-deployment.
- An external system has rate limits or maintenance windows affecting business flows.

Recording component relationships while omitting ordering, timing, and operational conditions leaves the dependency map short of capturing full risk.

## 3. Finding Unobserved Dependencies

No single technique uncovers every relationship. Combine checks across source code, configuration, data, runtime environments, and operational evidence.

### 3.1. Inspect Structure and Wiring Points

Locate where components are instantiated and wired together:

- Composition roots and dependency injection containers.
- Interface-to-implementation bindings.
- Service locators and singletons.
- Reflection, dynamic imports, plugin registries, or config-sourced class names.
- Factories, callbacks, and indirectly registered event handlers.
- Branches choosing implementations by environment or feature flag.

Answer: which implementation is chosen, in which environment, who instantiates it, and what is its lifecycle?

### 3.2. Inspect Configuration and Resources

Cross-check config files, deployment manifests, and operational docs to locate:

- Environment variable names and feature flags.
- Databases, schemas, tables, views, and access permissions.
- Cache namespaces and key conventions.
- Topics, queues, subscriptions, and message schemas.
- File paths, buckets, and sync schedules.
- External API endpoints and versions.
- Scheduled jobs, workers, and startup order.

Key names and resource names are clues for tracing usage sites. Verify both declarations and read/write sites.

### 3.3. Trace Data and Runtime Flows

Use logs, distributed traces, metrics, and audit records to check real relationships:

- Which services does a request traverse?
- Which components read or write data?
- Where are messages emitted and which consumers receive them?
- Does an operation invoke external services or background jobs?
- On failure, does the system retry, fall back, or route to another queue?

Runtime observation uncovers paths unclear in code. However, seeing no trace over a window does not mean a path cannot happen. The flow might be rare, scheduled, or active only in another environment.

### 3.4. Cross-Check With Owners and Operational Procedures

Some relationships are not fully captured in repositories. Service, database, or deployment pipeline maintainers can confirm:

- Do any other consumers or jobs use this resource?
- Are there manual integrations or exception-handling workflows?
- Do any environments use a different implementation?
- Are there backward-compatibility contracts or transition windows to preserve?

Record who confirmed, the confirmation date, and the scope they can speak to. Owner confirmation lowers uncertainty, though verifiable evidence should still be retained when risk is high.

### 3.5. Investigation Techniques Table

| Inspection area | Clues to look for | Discoverable dependencies |
|---|---|---|
| Source code | Imports, interfaces, factories, reflection, registries | Source and runtime dependencies |
| Composition root | Bindings, providers, lifecycles | Selected implementations and lifetimes |
| Configuration | Environment keys, feature flags, endpoints | Environment dependencies |
| Database | SQL, migrations, permissions, views, triggers | Data and schema dependencies |
| Broker | Topics, consumer groups, schemas, retries | Event dependencies |
| Files and storage | Paths, buckets, formats, sync schedules | Shared resource dependencies |
| Deployment | Manifests, jobs, health checks, startup order | Operational dependencies |
| Observability | Traces, logs, metrics, audits | Relationships occurring at runtime |
| Owners | Runbooks, operational confirmations, architecture decisions | Processes and off-code relationships |

## 4. Building an Assumption and Unknowns Register

### 4.1. Fields to Include

Do not scatter assumptions across ad-hoc notes or leave them only in meeting memory. Create a structured register and link it to components or relationships in the dependency map.

| Field | Content |
|---|---|
| ID | Unique identifier, e.g., A-01 or U-03 |
| Statement | Concrete statement about what is assumed or unknown |
| Related components | Involved components, contracts, data, or environments |
| Type | Business, data, runtime, config, operational, or integration assumption |
| Status | Unverified, investigating, confirmed, refuted, or accepted with guard |
| Current evidence | Files, code lines, configs, traces, tests, or owner confirmation |
| Confidence level | Low, medium, or high, with rationale |
| Impact if wrong | Affected behavior, data, security, operations, or deployment scope |
| Verification method | Concrete action to obtain evidence |
| Owner and due date | Who verifies and when results are needed |
| Updated date | When the status was last re-evaluated |

Confidence level is an informed judgment, not a precise probability. If using a rating scale, define it consistently within the team and do not turn an unsupported number into a pseudo-scientific conclusion.

### 4.2. Writing Testable Assumptions

A sentence like “the inventory service works normally” is too vague. Write concrete, conditional statements with clear verification methods.

Example:

- **Unclear:** The system reserves stock safely.
- **Testable:** When the same reservation request is resent with the same idempotency key, the system creates only one reservation.
- **Evidence needed:** API contract, idempotency handling code, and duplicate-send tests.
- **Impact if wrong:** Duplicate stock reservations could lower sellable inventory below actual stock.

A good assumption can be confirmed or refuted. It pinpoints precisely what the team is relying on.

### 4.3. Register Example

Suppose the team is changing how inventory is stored and events emitted after order creation:

| ID | Assumption or unknown | Status | Impact if wrong | Verification method |
|---|---|---|---|---|
| A-01 | Only Inventory Adapter writes to the reservation table | Unverified | Schema change breaks another job or service | Search all SQL, write permissions, and confirm with DB owner |
| A-02 | `reserve` handles idempotency keys | Investigating | Retries create duplicate reservations | Read implementation and run duplicate-send tests |
| U-01 | Other consumers read the `OrderCreated` topic directly | Unobserved | Schema change breaks hidden consumers | Check broker registry, configs, and consumer deployments |
| A-03 | Inventory cache invalidates after commit | Confirmed within integration test scope | Stale reads after reservation | Link test and note tested environment limits |

**Confirmed** status must accompany evidence scope. For example, integration tests in a test environment do not automatically prove all production environments share identical configuration.

### 4.4. Incorporating Unknowns Into Maps

Use distinct notation so readers do not confuse verified relationships with assumptions. Example:

~~~mermaid
flowchart LR
    ORDER[PlaceOrder] -->|Verified contract| INVENTORY[Inventory Adapter]
    INVENTORY --> DB[(Inventory Database)]
    REPORT[Reporting Job] -.->|Suspected: reads same table| DB
    BROKER[(Message Broker)] -.->|Unverified other consumers| OTHER[Unknown Consumer]
~~~

In the diagram:

- Solid arrows denote relationships verified within the noted scope.
- Dashed arrows denote assumed or unobserved relationships.
- Labels should cite evidence sources or what requires verification.

Do not use diagrams to hide uncertainty. If a relationship is unclear, mark it and link it to its register ID.

## 5. Assessing Assumption Risk

Not every assumption needs immediate verification. Prioritize by impact if wrong and likelihood of being wrong given current evidence.

### 5.1. Impact if Assumption Is Wrong

Evaluate consequences across these dimensions:

- **Business:** wrong orders, payments, access permissions, or inventory rules.
- **Data:** data loss, overwrites, duplication, or inconsistency.
- **Security:** privilege escalation, data leaks, or misused credentials.
- **Operations:** services failing to boot, jobs failing to run, or failed deployments.
- **Integration:** incompatible APIs, messages, or files for consumers.
- **Change scope:** other components needing simultaneous edits, retesting, or redeployment.

### 5.2. Prioritizing Verification

Qualitative buckets can be used:

| Priority | Characteristics | Action |
|---|---|---|
| High | Large impact, lacks reliable evidence, hard to recover | Verify before finalizing design or deploying |
| Medium | Moderate impact or partial evidence exists | Schedule verification during implementation |
| Low | Small impact, easy to recover, and controls exist | Record, monitor, and verify when related changes occur |

High-impact assumptions still take priority even if the team believes they are probably true. Conversely, an unclear assumption with minor consequences and easy recovery may be temporarily accepted if it has an owner and review trigger.

### 5.3. Do Not Equate Missing Evidence With Low Risk

When logs, documentation, or owner confirmations are absent, confidence should decrease. Never conclude a relationship is low risk simply because no trace was found.

For unobserved dependencies, record searched areas and search limits. For example: “Inspected service A source code; have not yet inspected jobs in repository B or production deployment config.” Such descriptions tell anyone taking over precisely what remains open.

## 6. Using the Register in a Real Change

Suppose a team wants to move inventory from an SQL table into a dedicated Inventory service. Before editing, the team might record:

1. **Verified:** `PlaceOrder` calls the `Inventory` contract; current implementation uses the SQL adapter.
2. **Assumed:** only the current adapter writes to the inventory table.
3. **Unobserved:** reporting dashboards and a legacy sync job may directly query that table.
4. **Assumed:** reservation operations can be safely retried.
5. **Unobserved:** whether staging and production share the same binding for the `Inventory` interface.

From these entries, the team derives concrete tasks:

- Search all queries reading/writing the inventory table and check DB permissions.
- Locate consumers, jobs, dashboards, and scripts using that data.
- Inspect which implementation is wired in each environment.
- Inspect idempotency, timeout handling, and retry behavior.
- Define data migration steps, cutover timing, and rollback plan.
- Add contract tests for `Inventory` and integration tests for the new adapter.

If a report is discovered reading the old table directly, that report becomes a verified dependency requiring evaluation. If after inspecting permissions, queries, configurations, and owner confirmations no consumers exist within the checked scope, the team can document a scoped conclusion. Do not claim zero consumers exist organization-wide without checking related systems.

## 7. Verifying and Closing Assumptions

### 7.1. Choosing Appropriate Verification Methods

Depending on content, you can use:

- **Code and configuration reading:** verify imports, bindings, queries, env vars, and data paths.
- **Static analysis or repository search:** find references to table names, topics, cache keys, APIs, or config keys.
- **Contract tests:** confirm adapters and consumers comply with published contracts.
- **Integration tests:** check connections, transactions, schemas, permissions, and behaviors against real resources in test environments.
- **Traces or logs:** confirm flows occur in a specific environment and timeframe.
- **Failure and retry tests:** verify timeouts, duplicate messages, disconnects, and recovery.
- **Owner confirmation:** clarify processes or integrations residing outside repositories.

Choose reproducible evidence. Verbal confirmation helps guide investigation, yet high-impact assumptions need supporting configurations, code, tests, or operational records.

### 7.2. Updating Statuses

When new evidence arrives, update the register:

- **UNVERIFIED:** insufficient evidence available.
- **INVESTIGATING:** owner assigned and verification underway.
- **CONFIRMED:** evidence supports statement within recorded scope.
- **REJECTED:** evidence refutes statement.
- **ACCEPTED_WITH_GUARD:** temporarily accepted alongside controls and review triggers.

Status names can adapt to team conventions. What matters is shared understanding of meanings and a traceable change history.

### 7.3. Criteria for Closing an Entry

Do not close an entry simply because a search was run. Define completion criteria upfront:

- Statement has been confirmed or refuted.
- Evidence and evidence scope are saved.
- Dependency map updated if new relationships were found.
- Tests or guardrails added when needed.
- Owners and analysts understand remaining limitations.
- If temporarily accepted, conditions and review dates are recorded.

A refuted assumption is also a valuable outcome: it stops the team from continuing to rely on a false premise.

## 8. Maintaining the Register as the System Evolves

A register quickly goes stale if built only once during a single analysis. Update it when:

- Adding or swapping an implementation for an interface.
- Changing database, API, event, or message schemas.
- Adding new jobs, workers, crons, or integrations.
- Changing environment variables, feature flags, or deployment topology.
- Changing read/write permissions or data ownership.
- An incident reveals a previously unknown dependency.
- Adding or removing a manual operational step.

During change reviews, ask: “Which assumptions does this change rely on?”, “Are any dependencies missing from the map?”, and “What evidence shows existing consumers stay compatible?”. These brief questions keep architectural awareness alive inside normal development workflows.

## 9. Recording Template for Projects

Each entry can follow this template:

~~~text
ID:
Type: ASSUMPTION | UNOBSERVED_DEPENDENCY
Statement:
Related components and contracts:
Environment scope:
Current evidence:
Evidence limitations:
Confidence level: LOW | MEDIUM | HIGH
Impact if wrong:
Verification method:
Owner:
Due date:
Status:
Updated date:
~~~

Filled example:

~~~text
ID: A-12
Type: ASSUMPTION
Statement: Retrying with the same requestId does not create additional reservations.
Related components and contracts: PlaceOrder -> Inventory.reserve
Environment scope: Order processing API and worker
Current evidence: Interface accepts requestId; have not read implementations of all adapters.
Evidence limitations: Production adapter and worker retry path not yet verified.
Confidence level: LOW
Impact if wrong: Duplicate stock holds, reducing sellable inventory.
Verification method: Inspect production adapter and run duplicate-send integration tests.
Owner: Inventory owning team
Due date: Before releasing retry changes.
Status: UNVERIFIED
Updated date: 2026-12-11
~~~

Never include passwords, tokens, secret keys, or personal data in templates. Record secret reference names or secret management locations if config traceability is needed.

## 10. Analysis Quality Self-Check

Before using results to decide change scope, check:

- [ ] Have verified facts, assumptions, and unobserved dependencies been distinguished?
- [ ] Have runtime, config, shared data, event, and operational dependencies been reviewed?
- [ ] Does every assumption have a concrete, testable statement?
- [ ] Does evidence state clear sources, timestamps, and limitations?
- [ ] Do confidence levels reflect evidence quality?
- [ ] Has impact if assumptions are wrong been evaluated?
- [ ] Do high-priority entries have owners and verification methods?
- [ ] Have newly discovered relationships been added to the dependency map?
- [ ] Do temporarily accepted entries have guardrails and review triggers?
- [ ] Are secrets and credentials excluded from the register?

**Conclusion:** Impact analysis always has limits tied to what the team can observe. Explicitly recording assumptions and unobserved dependencies turns uncertainty into trackable work: with statements, evidence, confidence levels, impact if wrong, and verification plans. When the register is maintained alongside the dependency map, teams have stronger grounding to bound change scope, design boundary tests, and reduce surprises from hidden relationships.
