# Surveying the Existing Model and Identifying Priority Business Areas

When applying Domain-Driven Design (DDD) to a running system, the starting point is not redrawing the entire architecture or replacing the database. First, it is necessary to understand which work the current system supports, where business rules reside, how data is created and used, what different names teams use for the same concept, and how changes in one area affect other areas.

Surveying the existing model is an activity that combines business discovery and technical investigation. The goal is to build a sufficiently reliable picture of processes, terminology, data, rules, applications, integrations, and pain points. From that picture, the development team and domain experts determine which area should be improved first, which area can remain as-is temporarily, and which boundaries can be used to separate the new model from the legacy system.

In DDD, priority does not equate to picking the module with the most lines of code or the oldest technology. A high-priority area typically has significant business impact, is causing practical difficulties, has measurable improvement potential, and has a clear enough scope to change safely. Conversely, an important part of the system with dense dependencies, poorly understood data, or no safe migration path may require a discovery and risk-reduction phase before refactoring.

This article presents how to survey the current model, gather evidence from business and code, identify domain boundaries, evaluate pain and value, build a priority matrix, and turn the results into an incremental improvement roadmap. The running example is a long-running e-commerce system with ordering, inventory management, payment, shipping, and customer support functions.

## 1. Objectives and Scope of the Survey

Surveying an existing system needs to answer several practical questions:

- Through which processes is the business creating value?
- What are the key business concepts, and are teams using them consistently?
- Do business rules live in code, the database, configuration, spreadsheets, or staff knowledge?
- Which applications and modules participate in a process?
- Which data is the authoritative source for each concept?
- Which areas change frequently, cause errors, or slow down work?
- Which areas can be separated or improved with acceptable risk?
- How do we know that a change has delivered better results?

It is not necessary to survey the entire system to the same depth. Start from the transformation goals, product scope, and the problems the business wants to solve. Then expand the survey to directly dependent systems.

### 1.1. Distinguishing a System Survey from a Technology Inventory

A technology inventory usually records programming languages, frameworks, databases, servers, versions, and infrastructure. This is useful data, but it is not enough to understand the business model.

For example, a Java application might contain ordering logic, pricing, stock reservation, and shipping dispatch. Another application might just be a UI calling an API. Looking only at a deployment diagram does not tell us which rules belong to Ordering, which belong to Inventory, and who is responsible for the final decision.

A DDD survey must combine three perspectives:

| Perspective | What to investigate | Common evidence |
|---|---|---|
| Business | Goals, processes, rules, exceptions, terminology | Interviews, workshops, operational docs, job shadowing |
| Data and model | Entities, relationships, states, data sources, change history | Schemas, queries, reports, events, exchange files |
| Technical and operational | Modules, APIs, jobs, integrations, errors, dependencies, deployment | Source code, logs, traces, dashboards, configs, system diagrams |

The three perspectives must be cross-checked. Documentation may state one rule, staff may perform another, and code may contain a third implementation. Those discrepancies are key findings of the survey.

### 1.2. Define Questions Before Collecting Data

Do not start with a request to read the entire codebase. That approach easily produces a large volume of technical notes without answering business problems.

Write survey questions tied to goals. For example:

- Why does changing a pricing policy take weeks?
- Why does the inventory quantity on screen differ from the sellable quantity?
- Why can a cancelled order still be sent to the shipping system?
- When customer information changes, which department needs to update the data and where?
- Which changes frequently break the payment process?

Good questions help identify the right people to interview, the data to inspect, and the code paths to investigate.

### 1.3. Define the Survey Outputs

A useful survey needs to produce concrete artifacts:

1. A business capability or process map at an appropriate level.
2. A glossary and concepts that currently have multiple meanings.
3. A list of business rules, exceptions, and where they are enforced.
4. A map of related applications, modules, data, and integrations.
5. A list of pain points with evidence and impact.
6. Hypothesized domain areas or bounded contexts to verify.
7. An evaluation matrix and proposed priority order.
8. Risks, dependencies, and unanswered questions.
9. A roadmap for further discovery or improvement with success criteria.

These outputs are working maps, not immutable truths. They need to be updated as the team learns more about the domain.

## 2. Start from Business Goals and Capabilities

DDD directs attention to the domain and how the business creates value. Therefore, start from what capabilities the business needs, rather than from a list of packages or database tables.

A business capability describes what the business is able to do and is relatively stable over time. Examples in e-commerce:

- Product catalog management.
- Pricing and promotion application.
- Order intake and management.
- Inventory and reservation management.
- Payment and refund processing.
- Delivery organization.
- Customer management and post-sale support.

A capability does not necessarily correspond one-to-one with a service, a team, or a database. It is a lens to organize the survey and communicate with the business.

### 2.1. Distinguish Capabilities from Processes

A capability answers what the business can do; a process describes a sequence of activities to accomplish a goal.

For example:

- Capability: order management.
- Process: receive order, verify info, check conditions, reserve stock, confirm order, and track status.

A process can span multiple capabilities. Placing an order may use pricing, inventory check, payment, and shipping capabilities. Do not force the entire chain into a single capability.

### 2.2. Identify Core and Supporting Capabilities

A rough classification can be made:

- **Core domain:** capabilities that create competitive advantage or determine how the business differentiates itself in the market.
- **Supporting subdomain:** capabilities necessary to operate but not a primary source of differentiation.
- **Generic subdomain:** common problems that can use standard solutions or external services.

This classification depends on business strategy, not code complexity. A pricing system may be a Core Domain for a retailer with unique pricing policies, yet only a Generic Subdomain in a business using fixed prices.

### 2.3. Use a Capability Map to Guide the Survey

A simple map:

```mermaid
flowchart TB
    A["E-commerce"]
    A --> B["Catalog and Content"]
    A --> C["Pricing and Promotions"]
    A --> D["Ordering"]
    A --> E["Inventory"]
    A --> F["Payment"]
    A --> G["Shipping"]
    A --> H["Customer and Support"]
```

This diagram is only an initial frame. Workshops with departments will clarify actual capabilities, responsibility boundaries, and overlaps. Do not turn a generic diagram into a target architecture before having evidence.

## 3. Gather Insights from Domain Experts

The current model often contains many rules that are not written in documentation. Some rules exist only in how staff handle exceptions or in agreements between departments.

### 3.1. Interview Around Real Work

Instead of asking generally how the ordering process works, ask participants to walk through a concrete case:

- From which channel is the order created?
- Who or which system confirms the order?
- What happens if a product is out of stock?
- When a customer changes the address after payment, who decides?
- When the payment gateway times out, what do staff check?
- When part of an order has been delivered and another part has not, how is the status represented?

Normal cases help explain the happy path; exception cases often expose the most important rules.

### 3.2. Observe Users Performing Their Work

Process documentation may be outdated. Observing staff working across screens, spreadsheets, emails, and internal tools helps uncover:

- Which steps require re-entering data.
- Which steps require phone calls or manual approvals.
- Which states staff infer themselves because the system does not represent them.
- Whether separate files are used as an alternative data source.
- What workarounds staff use to avoid system bugs.

Repeated workarounds are signals of gaps in the model or process. Do not rush to conclude that staff are doing it wrong; the system may not reflect actual work yet.

### 3.3. Use Examples and Stories Instead of Only Asking for Definitions

If teams disagree on the meaning of "confirmed order", ask them to give examples:

- If the address has been checked but stock has not been reserved, is it confirmed?
- If payment has been authorized but the warehouse has not reserved stock, what state is the order in?
- If part of the goods has been delivered, is the order considered complete?

Concrete examples help distinguish seemingly similar states and find places that need separate modeling.

### 3.4. Record Terms, Synonyms, and Ambiguous Words

Create an initial glossary:

| Term | Group using it | Current meaning | Question to verify |
|---|---|---|---|
| New order | Sales | Order just received | Have conditions been checked? |
| Confirmed order | Operations | May be waiting for stock reservation or already reserved | At which step does confirmation occur? |
| Reserved stock | Warehouse | Quantity temporarily held for an order | When does it expire? |
| Payment succeeded | Finance | Could mean authorize or capture | Which status does the gateway return? |
| Delivered | Shipping | Carrier reports delivered | Is customer delivery confirmation needed? |

A word having multiple meanings is not necessarily a bug. In different Bounded Contexts, the same word can have separate models. What matters is identifying and documenting the context of use.

### 3.5. Run Event Storming or Process Workshops

Event Storming can help a team explore business event flows over time. Start with events that have occurred such as OrderPlaced, StockReserved, PaymentAuthorized, and ShipmentDispatched. Then ask which command produces the event, which actor triggers it, which policy reacts, and what data is needed.

Workshops help find:

- Key events.
- Decisions and rules.
- Waiting points or asynchronous processing.
- Participating systems or departments.
- Places with multiple interpretations.
- Manual steps or exceptions.

You do not need to finish a company-wide Event Storming before prioritizing. A short workshop can be used for the most painful process.

## 4. Investigate the Codebase and Technical Structure

After having an initial business picture, trace how the system implements those concepts.

### 4.1. Trace a Use Case End-to-End

Pick a meaningful action, such as placing an order, and trace:

1. Which API or UI receives the request?
2. Which service does the controller or message handler call?
3. Do rules live in an Aggregate, a service, or scattered across multiple layers?
4. Which repository reads and writes the data?
5. Are database procedures, triggers, or background jobs invoked?
6. Are messages sent or external systems called?
7. In which tables is state updated?
8. Where are errors handled and retried?

A sequence diagram of the actual execution path can be more useful than a general package diagram.

### 4.2. Find Hidden Rules in Code

Business rules can appear as:

- `if/else` conditions in Services.
- SQL procedures or triggers.
- Database constraints.
- Feature flags or configuration.
- Status code tables.
- Scheduled jobs.
- Mapping rules in API adapters.
- Logic duplicated across multiple modules.

Do not only look for classes named Order or Inventory. Search for conditions and data updates related to the process described by experts.

### 4.3. Inspect the Schema and Actual Data

The schema shows storage structure, but does not always express semantics. Examine:

- Primary keys and foreign keys.
- Unique constraints and check constraints.
- Status columns, timestamp columns, and soft-delete flags.
- History or audit tables.
- One-to-many relationships and join tables.
- Duplicate, null, or invalid data.
- Columns with different names storing the same concept.

Actual data can show which states are rarely used, which fields are always null, or whether the same customer has multiple IDs. These are clues for investigation, not automatic conclusions about business rules.

When data contains personal or sensitive information, use only authorized data samples and anonymize according to organizational policy. There is no need to copy all production data to a developer machine for surveying.

### 4.4. Map Integrations and Dependencies

For each API, message, file, or database link, record:

- Sender and receiver.
- Business purpose.
- Contract or schema.
- Frequency and timing of exchange.
- Synchronous or asynchronous mechanism.
- Authoritative data source.
- Retry, timeout, and error-handling behavior.
- Who owns the contract and can change it.

A module with little code but many dependent systems can carry high migration risk. A dependency map helps avoid prioritizing based only on size or pain level.

### 4.5. Use Logs and Traces for Verification

Logs, metrics, and distributed traces can answer:

- How many modules does a request pass through?
- Which APIs have high error rates?
- Which jobs frequently overrun?
- Which database is a bottleneck?
- Do timeouts occur before or after data writes?
- Is an operation processed repeatedly?

Operational data helps quantify problems. However, logs only show what the system records; if a rule lacks instrumentation, interviews or code reading are required to understand it.

## 5. Build a Map of the Current Model

After collecting data, synthesize it into a map that business and engineering can discuss together.

### 5.1. Map Concepts and Responsibilities

For each area, record:

- Business goal.
- Core concepts.
- Key actions and states.
- Decision rules.
- Responsible person or department.
- Related applications and modules.
- Data created, read, and updated.
- Dependent systems.

Example:

| Area | Key concepts | Key decisions | Current system |
|---|---|---|---|
| Ordering | Order, OrderLine, OrderStatus | Can the order be placed/cancelled? | Order module in monolith |
| Inventory | StockItem, Reservation | Is there enough stock to reserve? | Warehouse service and inventory DB |
| Payment | Payment, Authorization, Refund | Has the amount been authorized/captured? | Payment adapter |
| Shipping | Shipment, Tracking | Where is the parcel? | Logistics integration |

This table is an initial hypothesis. Ownership and the meaning of each concept must be verified with the teams.

### 5.2. Distinguish the Logical Model from the Deployment Diagram

A Bounded Context may reside inside a monolith package, a shared database, or multiple applications. Conversely, a single application may contain multiple Bounded Contexts.

Do not infer bounded contexts from service, repository, or database schema names. Context boundaries are determined by language, model, and business responsibility; deployment boundaries are a technical decision that can change later.

### 5.3. Identify Duplicated Models and Over-Shared Models

Common signs:

- The same `Customer` class is used for sales, support, billing, and shipping.
- A `Status` enum has too many values serving multiple processes.
- One service is responsible for updating data across multiple capabilities.
- A shared table stores states for multiple resource types.
- Modules must know each other's internal fields.
- A small change in one area forces multiple teams to release together.

These signs may indicate unclear domain boundaries. However, sharing data or code is not automatically wrong. Check whether teams truly share the same language and rules or are merely sharing a technical structure.

### 5.4. Record Areas of Uncertainty

Each finding should have a status:

- Verified by multiple sources.
- Supported by evidence but needs expert confirmation.
- Hypothesis requiring further investigation.
- No data yet.

For example: "The Order module owns the final selling price" may be inferred from code, but a Pricing expert must confirm the pricing policy and price-lock timing. Clearly marking confidence levels avoids turning guesses into target architecture.

## 6. Identify Business Areas Needing Improvement

Not every area with old code needs to be migrated first. Prioritization should be based on business impact, pain level, improvement opportunity, readiness, and risk.

### 6.1. Signs an Area Is Causing Pain

An area may deserve attention when:

- Policy changes take a long time or frequently cause bugs.
- Multiple teams must coordinate manually to complete a task.
- Business rules are duplicated or contradictory across modules.
- Data is unreliable or must be reconciled with spreadsheets.
- Error, refund, or manual handling rates are high.
- A new feature cannot be experimented on without affecting other systems.
- A group of experts has to re-explain the same rule to multiple teams.
- The system depends on a few individuals holding undocumented knowledge.

### 6.2. Assess Business Impact

Tie pain points to measurable outcomes or concrete consequences:

- Lost revenue due to incomplete orders.
- Staffing cost for manual processing.
- Time to bring a new pricing policy to market.
- Late delivery rate due to incorrect stock reservation.
- Number of failed payment reconciliations.
- Time needed to resolve an incident.
- Impact on customers or regulatory obligations.

If metrics are not yet available, clearly mark them as estimates and propose a way to measure them. Do not fabricate numbers just to fill in a priority table.

### 6.3. Distinguish Pain Level from Priority Level

A module may be very unpleasant to work with yet have low importance to current strategy. Another capability may not have caused many incidents yet, but is a bottleneck preventing the business from launching a new product.

Prioritization needs to consider all of:

- Business value if improved.
- Current pain level.
- Urgency or mandatory obligations.
- Solvability through controlled change.
- Dependencies and risks.
- Ability to measure outcomes.

Do not use bug count or lines of code as the sole proxy for value.

## 7. Use a Matrix to Rank Priorities

A matrix helps the team compare areas using consistent criteria. A 1–5 scale can be used, where 1 is low and 5 is high.

Example criteria set:

| Criterion | Illustrative weight | Question |
|---|---:|---|
| Strategic value | 25% | Does improving this area create advantage or support a key goal? |
| Current pain level | 20% | How severe are errors, manual costs, or delays? |
| Frequency of change | 15% | Do rules or requirements here change frequently? |
| Impact scope | 15% | How many users, processes, or capabilities are affected? |
| Separability and readiness | 15% | Are boundaries, data, and accountable owners clear enough? |
| Migration safety | 10% | How safely can this be migrated and rolled back? |

For positively aligned criteria, higher scores mean higher priority. For migration safety specifically, a higher score means lower risk or that reliable mitigations already exist. If an organization prefers scoring risk in the opposite direction, the formula must invert it before summing.

The total score can be calculated as:

```text
Priority score = Σ (criterion score / 5 × weight)
```

Weights are illustrative only. The business can adjust them according to strategy and obligations in the current phase. Record the rationale for scores and who confirmed them.

### 7.1. Scoring Example

Suppose the team surveys three areas:

- Ordering: frequent policy changes and direct impact on the buying experience.
- Inventory: reservation discrepancies cause order cancellations, but it depends heavily on warehouse devices and systems.
- Customer Support: many manual operations, relatively isolated technical scope.

Hypothetical score table:

| Criterion | Weight | Ordering | Inventory | Customer Support |
|---|---:|---:|---:|---:|
| Strategic value | 25% | 5 | 4 | 3 |
| Current pain level | 20% | 4 | 5 | 4 |
| Frequency of change | 15% | 5 | 3 | 3 |
| Impact scope | 15% | 5 | 4 | 3 |
| Separability and readiness | 15% | 3 | 2 | 4 |
| Migration safety | 10% | 3 | 2 | 4 |
| **Total score / 5** | **100%** | **4.25** | **3.45** | **3.40** |

Under these assumptions, Ordering has the highest score and is a reasonable candidate for deep discovery or a pilot. Inventory has very high pain but low separability and migration safety; it may need a phase to clarify data flows and reduce dependencies before migration. Customer Support could be a lower-risk technical pilot candidate if the goal is to validate the deployment process.

Scores do not automatically decide the order. If Inventory is causing major financial loss or has mandatory compliance controls, the business may prioritize addressing that risk first. The matrix makes the discussion transparent; it does not replace the decision of accountable leaders.

### 7.2. Add Exclusion Conditions and Risk Flags

A high total score does not mean starting immediately. Prerequisites may be needed:

- No business owner yet.
- Insufficiently reliable data for reconciliation.
- Dependent systems lack a test environment.
- Source of truth not yet identified.
- No rollback plan.
- Change risks affecting financial or legal obligations.

Record these conditions separately from the score. A decision may be "prioritize further investigation" rather than "prioritize implementation".

### 7.3. Distinguish Discovery Priority from Migration Priority

These are two different decisions:

- **Discovery priority:** areas with high uncertainty, high impact, or risks that must be understood clearly.
- **Migration priority:** areas with sufficient value, clear enough scope, verifiability, and a safe transition plan.

An area may top the discovery list without being the first implementation candidate.

## 8. Identify Bounded Contexts from Survey Evidence

After understanding capabilities, processes, and language, the team can propose Bounded Contexts. These are hypotheses about model boundaries that must be validated with the business.

### 8.1. Signs Models May Belong to Different Contexts

- The same word has different meanings or lifecycles.
- Teams have distinct rules and responsibilities.
- One team needs to change a model without another team being affected.
- Data has different authoritative sources.
- Behaviors have different invariants.
- One model is used for transactions while another is used for reporting or operations.

For example, Customer in Sales may focus on customer relationships and segmentation; Customer in Billing may focus on legal details and billing addresses. They do not necessarily have to share a single Customer Entity.

### 8.2. Do Not Use Team or Database as the Sole Boundary

A current team may own multiple responsibilities due to organizational history. A shared database may hold multiple models. A Bounded Context may not yet be split into an independent service.

Define boundaries by language, model, and responsibility first; only then choose how to organize code, data, and deployment.

### 8.3. Draw a Preliminary Context Map

Example:

```mermaid
flowchart LR
    C["Product Catalog"]
    P["Pricing"]
    O["Ordering"]
    I["Inventory"]
    Y["Payment"]
    S["Shipping"]

    C --> P
    P --> O
    O --> I
    O --> Y
    O --> S
```

The diagram only shows relationships that need investigation; it does not assert that all are synchronous calls or direct dependencies. Relationship types, data direction, contracts, ownership, and error handling must be added as understanding deepens.

### 8.4. Identify Which Context Is the Core Domain

Not every context needs custom design or equal investment. A supporting context can use standard solutions; a core context may need a deep model, regular involvement of domain experts, and a stable team.

Classifying Core, Supporting, and Generic helps decide investment levels. Do not equate the Core Domain with the largest or most technically complex module.

## 9. Analyze Dependencies and Migration Readiness

An area may have high value yet be very hard to separate due to many hidden dependencies. Before proposing changes, understand its incoming and outgoing paths.

### 9.1. Build a Dependency Map

For each area, record:

- Which modules call into it?
- Which modules does it call out to?
- Does it share databases or tables?
- Does it directly access tables of other areas?
- Do batch jobs or reports read its data?
- Are there messages or files exchanged?
- Do external clients depend on its API?
- Is there historical data or in-flight work that must be preserved?

A dependency diagram should show both data flow and control flow. A module may not call an API directly yet still depend on another module's database table.

### 9.2. Assess Coupling and Cohesion

Signs of high coupling:

- A schema change forces multiple modules to be modified together.
- Multiple modules update the same record.
- Queries directly join tables belonging to another capability.
- Sharing enums or domain classes despite different semantics.
- A service coordinates multiple unrelated rules.

Signs of low cohesion:

- A module contains behaviors belonging to multiple business goals.
- Module names do not reflect their responsibilities.
- Changing an unrelated rule still affects the module.
- A team cannot clearly explain which capability a module serves.

Code metrics such as dependency count or imported module count can help, but must be combined with business understanding. There is no universal numeric threshold to define a good bounded context.

### 9.3. Assess Observability and Testability

An area is more ready for migration when:

- Tests cover important behaviors.
- Logs/metrics exist to compare before and after.
- Test data or a way to generate representative data exists.
- Part of the system can be run independently.
- Contracts exist with dependent parties.
- There is a way to reconcile old and new results.

If these do not exist yet, the first step may be adding characterization tests, instrumentation, or contract tests before changing architecture.

## 10. Determine a Strategy for Each Area

Not every area needs a rewrite. Survey findings can lead to several directions:

| Option | When appropriate | Action |
|---|---|---|
| Keep as-is | Stable system, low improvement value | Maintain and monitor |
| Improve in place | Localized issues, boundaries already clear enough | Refactor incrementally, add tests |
| Wrap legacy system | Cannot replace yet but needs a clear interface | Create adapter or façade |
| Split model | Language and responsibilities have diverged | Establish context boundary and contract |
| Replace incrementally | Can shift one capability at a time | Strangler pattern or route by function |
| Replace completely | Small scope, few dependencies, clear migration path | Plan a controlled cutover |

### 10.1. Wrap Legacy Systems with an Anti-Corruption Layer

If the legacy system uses unsuitable concepts or APIs, an adapter can be created to translate between the new model and the old model.

For example, the legacy system has a `status_code` field with numeric values and unclear semantics. The new Ordering context can use a clear `OrderStatus`; the adapter translates between the two representations and centralizes handling for unmappable cases.

An Anti-Corruption Layer protects the new model from being pulled into old structures. However, it does not automatically solve all data or rule issues. Translation cases, errors, and limitations must be documented clearly.

### 10.2. Use Strangler Fig for Incremental Replacement

New functionality can be placed inside a separate boundary, then use cases are routed one by one from the old system to the new system. During transition, some functions still run on legacy while others have moved to the new model.

What needs to be controlled:

- Which function is owned by which system?
- Which data is the authoritative source?
- Is there dual writing, and if so, how is reconciliation done?
- Which route decides where requests go?
- How to roll back if the new version has bugs?
- When can the old path be removed?

Do not let two systems both act as the authoritative source for the same data without clear synchronization rules.

### 10.3. Do Not Start with Microservices If Boundaries Are Unclear

Splitting deployments when models and ownership are unclear can create a distributed monolith: multiple services still sharing a database, making dense cross-calls, and having to release together.

You can start with a modular monolith where Bounded Contexts are separated in code and contracts. Only consider splitting services when deployment, scaling, or ownership needs genuinely demand it.

## 11. Choose a Valuable Pilot with Controllable Scope

A pilot validates hypotheses about domain boundaries, ways of working, and migration strategy before scaling out.

A suitable pilot typically has:

- Business value clear enough to measure.
- A group of domain experts ready to participate.
- A relatively limited use case scope.
- Controllable data and dependent systems.
- A way to run in parallel or roll back.
- Observable results within a reasonable timeframe.

It is not necessary to pick the simplest area. If the pilot is too trivial, the team cannot verify real issues. Nor should you pick the most critical area with poorly understood risks if operational safeguards are not yet in place.

### 11.1. Pilot Selection Example

Suppose the e-commerce system has three candidates:

- Customer Support: many manual operations; screens and queries can be separated first.
- Pricing: strategically important, but promotion rules are complex and change continuously.
- Inventory Reservation: directly affects ability to sell, depends on warehouse equipment and multi-system synchronization.

A possible roadmap could be:

1. Deeply explore Pricing to align terminology, policies, and data sources.
2. Choose a well-scoped Customer Support flow to validate creating a context boundary and adapter.
3. Add contract tests and reconciliation for Inventory before changing reservation behavior.
4. Migrate a small-scope Pricing rule once the model and tests are reliable enough.

This is only an example. A real roadmap must be based on scores, dependencies, urgency, and team capacity.

### 11.2. Define Success Criteria Before Starting

Do not use vague criteria like cleaner code. Measure outcomes tied to the problems:

- How much the time to change a policy decreases (from X to Y).
- How much the error rate from wrong status updates decreases.
- How the number of manual steps in a process decreases.
- How deployment time for a change improves.
- How data reconciliation success rate increases.
- Whether the number of modules affected by one change decreases.
- Whether rollback is achievable within the target time.

Metrics need a baseline before implementation. If no baseline exists, measure it first during the survey phase.

## 12. Turn Survey Results into a Roadmap

A migration roadmap should be sliced by valuable capabilities or use cases, not just by technical layers such as database first, service second, UI last.

### 12.1. Create a Current State and Target State Map

For each area, record:

- Current state: current practices and issues.
- Target hypothesis: desired model or boundaries.
- Gap: differences in data, rules, contracts, and responsibilities.
- Transition: steps to move from current to target.
- Exit criteria: conditions to retire the old way.

Example:

| Item | Current | Target hypothesis |
|---|---|---|
| Order status | Enum shared across multiple modules | Ordering owns a dedicated `OrderStatus` |
| Stock reservation | Ordering service updates inventory tables directly | Inventory provides a `reserve` behavior |
| Pricing | Multiple modules recalculate prices | Pricing provides a quote with a contract |
| Shipping | Reads order tables directly | Receives Integration Events / stable contract |

Target hypotheses need validation. Survey findings may show that a part should be kept as-is or use a standard solution instead of building a new model.

### 12.2. Slice Vertically

A vertical slice goes through UI, application, domain, and persistence to complete a specific business behavior. For example, migrating a "view order status" or "change shipping address" flow can validate the entire contract.

Migrating layer by layer can create a long period with no complete functionality and make value hard to measure. Nevertheless, some foundational work such as data normalization or creating adapters may need to happen first.

### 12.3. Manage Data During Transition

Data is often the hardest part of migration. Determine:

- Who is the owner of each table or field?
- Is there dual writing?
- Is synchronization via events, CDC, batch, or API?
- How are missing or duplicate records detected?
- Is historical backfill required?
- What are the rules for handling invalid data?
- At cutover, how do we verify both sides are equivalent?
- Can we return to the old system without losing updates?

Do not treat copying tables as completing migration. The new model may have different semantics, requiring value transformation and data validation against business rules.

### 12.4. Design Rollback and Stop Points

Before each cutover, define:

- Conditions allowing traffic switch.
- Metrics and alerts to monitor after switch.
- Thresholds that trigger rollback.
- Who has decision authority.
- How data generated while running on the new system will be handled if reverting.
- Whether a short write freeze or compensating synchronization is needed.

Code rollback is easier than rolling back transformed data. Plan for both.

## 13. Managing Uncertainty and Evidence

Surveying a legacy system rarely provides complete information upfront. Manage unknowns rather than filling them with assumptions.

### 13.1. Use a Findings Register

A finding should include:

| Field | Content |
|---|---|
| ID | Finding identifier |
| Finding | Observed fact |
| Evidence | Confirming person, code path, log, query, or document |
| Impact | Effect on process or customers |
| Confidence | Verified, evidence-backed, hypothesis |
| Open questions | What needs further investigation |
| Owner | Person accountable for verification |
| Due date | When an answer is needed |

For example: "The same order can have status PAID in the Order DB and PENDING in the Payment DB". Evidence must specify the timestamp, update flow, and authoritative source; looking at two records at different times might simply reflect normal latency rather than corrupted data.

### 13.2. Distinguish Symptoms from Root Causes

Symptom: staff have to re-enter the shipping address.

Possible causes differ:

- No API to share data.
- Access permissions prevent synchronization.
- Two contexts have different address semantics.
- The process requires re-confirming the address.
- Customer data lacks an authoritative source.
- The old UI does not support selecting a saved address.

If you only fix the data-entry action without understanding the root cause, the issue may reappear in another step.

### 13.3. Ask Verifiable Questions

Instead of "this module has high coupling", record:

- When changing the `order_status` column, which applications are affected?
- How many modules read the `orders` table directly?
- Which jobs update status without calling Order Service?
- Which changes require simultaneous release?
- Which tests currently protect state transitions?

Concrete questions turn observations into actionable investigation and evidence.

## 14. Common Pitfalls

**Starting from technology instead of business.** Upgrading a framework or splitting a database will not necessarily solve pain points. Start from the capability and rules that need improvement.

**Reading code without talking to business users.** Code reflects implementation, not necessarily all real work. Combine interviews, observation, and code investigation.

**Trusting old documentation as the sole source of truth.** Processes may have changed. Cross-check docs with live operations and data.

**Inferring Bounded Contexts from packages or databases.** Current technical structure may not reflect model boundaries. Base boundaries on language, rules, and ownership.

**Picking the largest area first.** Size does not equate to value or separability. Evaluate impact, risk, and scope.

**Picking only the easiest area.** A pilot that is too small may fail to validate key hypotheses. Choose a scope that is valuable yet controllable.

**Treating scores as automatic decisions.** Matrices depend on assumptions and weights. Document rationales, uncertainties, and prerequisites; final decisions require accountable people.

**Treating pain level as immediate migration priority.** The most painful area may carry high risk or heavy dependencies. You may prioritize discovery, instrumentation, or risk reduction first.

**Splitting microservices when ownership is unclear.** This can produce a distributed monolith. Clarify contexts and contracts before splitting deployments.

**Copying a database and calling migration done.** Data must be semantically transformed, reconciled, and backed by a cutover/rollback plan.

**Having no baseline and success criteria.** You cannot know whether improvements created value. Measure the current state before making changes.

**Not recording hypotheses and open questions.** Later teams may mistake guesses for facts. Record evidence sources and confidence levels for each finding.

## 15. Step-by-Step Survey and Prioritization Process

A practical process can include the following steps:

1. **Define goals and scope.** Select the business problem to solve, user groups, and related processes.
2. **Create an initial capability map.** List main capabilities and hypothesize Core, Supporting, and Generic classifications.
3. **Interview and observe.** Gather real stories, exceptions, terminology, and workarounds.
4. **Build a glossary.** Record terms, definitions, user groups, and ambiguities.
5. **Trace use cases through the system.** From API/UI through services, domain, repositories, database, and integrations.
6. **Inspect data and operations.** Cross-check schemas, authorized sample data, logs, metrics, traces, and errors.
7. **Map the current model and dependencies.** Document responsibilities, data sources, control flows, and contracts.
8. **Propose bounded contexts.** Base them on language, invariants, ownership, and change lifecycles.
9. **Record pain points with evidence.** Quantify impact or explicitly note missing measurements.
10. **Score priorities.** Use consistent criteria, record rationales and risk flags.
11. **Separate discovery priority from migration priority.** Choose what needs deeper understanding before selecting a pilot.
12. **Define the pilot and success criteria.** Choose a valuable slice with clear scope and feasible rollback.
13. **Build a migration roadmap.** Define adapters, data, contracts, cutover, observability, and retirement conditions for old paths.
14. **Update the map with new evidence.** Treat surveying as a continuous activity throughout migration.

## 16. Comprehensive Example: Surveying a Long-Running Ordering System

A business uses a monolith to manage orders. Staff report that cancelling an order sometimes fails to release stock; the inventory dashboard does not match sellable quantities; changing promotion policies requires modifying multiple modules.

### 16.1. Findings from the Business

Workshops reveal:

- Sales calls an order "confirmed" right after checking customer information.
- Warehouse only considers stock reserved when a valid reservation exists.
- Finance calls payment "successful" when the gateway returns authorization, even though funds have not been captured yet.
- Customer support can request cancellation, while warehouse and payment handle separate steps.
- Some orders are split into multiple shipments.

Terms that seemed unified actually represent different states. The team records a glossary and identifies the need to clarify state transitions across Ordering, Inventory, Payment, and Shipping.

### 16.2. Findings from Code and Data

Code investigation shows:

- `OrderService` directly updates the `inventory_reservation` table.
- A scheduled job releases expired reservations.
- A payment adapter writes status into a shared table.
- The dashboard reads directly from multiple tables.
- Promotion pricing is recalculated in three places.
- A database trigger automatically modifies the `order_status` flag.

The team further traces jobs and triggers because they can alter state outside Application Service paths. Existing tests only mock Repositories, so they have not verified database behavior.

### 16.3. Boundary Hypotheses

The team proposes:

- Ordering owns the Order lifecycle and decides which state transitions an order can make.
- Inventory owns Stock and Reservation.
- Payment owns Authorization, Capture, and Refund.
- Shipping owns Shipment and Tracking.
- Pricing owns quotes and promotion rules.

These are hypotheses for experts to verify. For example, if Pricing is only a simple set of rules without separate ownership, it might remain a module inside Ordering. Do not split contexts just to reach a target number of services.

### 16.4. Ordering the Work

The team evaluates Ordering as having high strategic value and high pain, and can select an order cancellation use case as the first slice. Inventory requires deeper discovery into reservations, background jobs, and stock data. Pricing needs alignment on price and promotion semantics before replacing distributed logic.

The first deliverable does not have to be rewriting `OrderService`. The team can:

1. Add characterization tests for the current ordering and cancellation flows.
2. Identify the authoritative source for reservations.
3. Create an adapter so Ordering requests Inventory to reserve or release stock via a contract.
4. Reconcile old and new states within a small scope.
5. Switch a flow that can be rolled back.
6. Monitor stuck reservation rates and cancelled orders that failed to release stock.

### 16.5. Measuring Results

The baseline can include:

- Number of cancelled orders whose reservation still exists.
- Average time to process a cancellation request.
- Number of times staff must intervene manually.
- Discrepancy rate between the dashboard and warehouse data.
- Deployment lead time for status changes.

After the pilot, compare using the same measurements. If errors drop but cancellation takes excessively longer, adjust the process or contract. Migration must improve overall outcomes, not merely move code to a different place.

## 17. Checklist for Surveying and Selecting Priority Areas

**Goals and Business**

- Is the business problem to solve clearly described?
- Are main capabilities and processes identified?
- Have domain experts and people doing the work been interviewed?
- Have exceptions and workarounds been recorded?
- Have ambiguous terms been clarified by context?

**Model and Technical**

- Has at least one use case been traced end-to-end?
- Have rules in code, database, jobs, and configuration been found?
- Have schemas and authorized sample data been inspected?
- Have integrations, dependencies, and authoritative data sources been recorded?
- Do Bounded Context hypotheses have evidence and confirming stakeholders?

**Pain Points and Priority**

- Are pain points tied to business impact?
- Is there a baseline or measurement plan?
- Have strategic value, pain level, frequency of change, and impact scope been considered?
- Have separability, readiness, and risk been scored separately?
- Have discovery priority and migration priority been distinguished?
- Have prerequisites and risk flags been recorded?

**Roadmap**

- Does the pilot have clear value and scope?
- Are domain experts and technical owners involved?
- Have contracts and authoritative sources been defined?
- Are characterization tests, data reconciliation, and operational observability in place?
- Are cutover, rollback, and handling of newly created data planned?
- Are success criteria measurable?

**Knowledge Management**

- Does each finding have an evidence source and confidence level?
- Do open questions have owners and verification deadlines?
- Are the glossary, capability map, context map, and dependency map updated?
- Do architectural decisions clearly state assumptions and rationales?

## 18. Conclusion

Surveying the existing model is the foundational step when introducing DDD into a running system. The development team must simultaneously understand how the business works, business language and rules, data structures, code paths, integrations, and operational behavior. Looking only at source code or database diagrams will not reveal the full real model.

Priority areas should be selected based on strategic value, pain level, change frequency, impact scope, separability, and migration safety. A scoring matrix makes trade-offs transparent, but final decisions must consider evidence, uncertainty, dependencies, and business obligations. At the same time, distinguish where deep discovery is needed from where migration is ready to begin.

Good survey output is not a massive architectural blueprint. It is a verifiable body of knowledge: capabilities and processes, a glossary, hypothesized models and boundaries, evidence-backed pain points, a dependency map, priority order, and a pilot roadmap with success criteria. This understanding enables the team to improve incrementally, protect current operations, and gradually shape a domain model that better fits how the business actually operates.
