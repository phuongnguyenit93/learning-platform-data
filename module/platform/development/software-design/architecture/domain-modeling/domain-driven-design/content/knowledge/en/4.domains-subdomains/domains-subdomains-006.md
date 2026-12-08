# Choosing Build, Buy, or Integrate Based on Subdomain Characteristics

When designing an enterprise system, development teams routinely have to decide which capabilities to build in-house, which to buy from a vendor, and which to connect to an external system or service. This is simultaneously a product, business, and architectural decision. Choosing poorly can cause an enterprise to spend years building a commodity capability, or hand over its source of competitive advantage to a product unable to reflect its unique rules.

Domain-Driven Design (DDD) provides a useful lens for this decision: classifying subdomains by their role in business operations. A core subdomain typically requires dedicated investment in domain understanding and proprietary development capability. A supporting subdomain is necessary for operations yet rarely creates direct competitive differentiation. A generic subdomain addresses a common problem encountered by many enterprises. This classification helps teams ask the right questions before selecting an implementation approach.

There is no mechanical rule that every core subdomain must be built in-house or every generic subdomain must be bought. The decision also depends on strategy, off-the-shelf product fit, team capability, total cost of ownership, risk, and future changeability. The goal is to focus internal resources on capabilities worth differentiating while maintaining strong control over external dependencies.

## 1. Identify Subdomains Before Choosing an Implementation Approach

### Domain, Subdomain, and Bounded Context Play Different Roles

A **domain** is the field of activity an enterprise addresses, including its goals, rules, workflows, and terminology. A **subdomain** is part of a domain, typically corresponding to a group of business problems or capabilities with distinct goals and logic. Dividing a domain into subdomains helps teams understand what work the enterprise performs and which parts create value.

A **bounded context** is a boundary within which a domain model and ubiquitous language have consistent meaning. One subdomain may be realized in one or more bounded contexts; one bounded context may also encompass model portions serving multiple related capabilities. Therefore, do not treat subdomain and bounded context as two names for the same concept.

The core, supporting, and generic classification describes the strategic role of a business area. Bounded context describes model and language boundaries. The build, buy, or integrate choice decides how the enterprise owns and delivers that capability. These three lenses complement each other while answering three different questions.

### Three Types of Subdomains

| Subdomain Type | Characteristics | Strategic Question | Common Direction to Consider |
|---|---|---|---|
| **Core subdomain** | Contains capabilities, rules, or knowledge creating significant differentiation; often complex and tied to competitive edge | "Which capability makes customers choose us or lets us outperform competitors?" | Prioritize owning the knowledge and model; often consider building the differentiating part |
| **Supporting subdomain** | Required for the core subdomain to operate, though typically not a strategic differentiator itself | "Which operation does this capability support and how custom are its requirements?" | Build custom portions, buy a suitable product, or simplify the workflow |
| **Generic subdomain** | Common problem with relatively standardized solutions and many market offerings | "Does the enterprise have a clear competitive reason to solve this common problem itself?" | Often consider buying, subscribing to a service, or adopting an off-the-shelf solution |

For instance, at an online retailer, product curation algorithms and personalized promotions may be core subdomains if they form a competitive edge. Warehouse shift scheduling may be a supporting subdomain. Sending transactional emails may be a generic subdomain. Yet for an email-platform company, email delivery could be a core subdomain. Classification always depends on the enterprise's strategy and context.

A capability can change types over time. As markets mature, a once-differentiating workflow can become an industry standard. Conversely, a supporting capability can turn strategic when an enterprise expands its business model. Treat classifications as evidence-based assessments at a point in time, not permanent labels for the entire system lifecycle.

## 2. Understanding the Three Options: Build, Buy, and Integrate

### Build

Building means the enterprise designs, develops, and takes responsibility for maintaining the software or business capability itself. The team may build the entire solution or build only the custom model and rules, while relying on libraries, infrastructure platforms, or external services for commodity pieces.

Building fits when custom rules have strategic significance, off-the-shelf products cannot satisfy them without distorting the business, or the enterprise needs deep control over behavior and roadmap. In return, the enterprise must invest in staffing, time, operations, security, support, upgrades, and edge-case handling.

Build does not mean writing everything from scratch. A core system can use managed databases, identity services, observability platforms, and common libraries. What must be owned in-house are the differentiating model, decisions, and rules; shared technical components can be standardized.

### Buy

Buying means adopting a commercial product, SaaS, platform, or off-the-shelf solution to deliver a capability. The enterprise pays licensing, subscription, usage, or implementation fees under vendor terms.

Buying fits when workflows are relatively common, market products are mature, needed features are available, and benefits outweigh costs and lock-in risk. Bought solutions can shorten time to market and bring operational practices the enterprise does not yet have.

However, subscription price does not reflect total cost. Account for configuration, customization, integration, data migration, training, upgrades, support, and vendor exit costs. If a product forces the enterprise to alter core rules or introduces too many workarounds, early speed gains can be wiped out.

### Integrate

Integrating means connecting a capability provided by another system, partner, or vendor into the enterprise's operations. Integration can use APIs, events, queues, file exchange, standard protocols, or another mechanism depending on context.

Integration often accompanies buying: an enterprise buys a payment service and integrates it into checkout. Yet integration can also connect an existing internal system, a logistics partner, or a shared corporate platform. Thus, integrate describes how external capabilities are connected and used; it is not necessarily a standalone alternative to build or buy.

Integration is more than a successful API call. Both sides must agree on data semantics, states, ownership, error handling, sync timing, security, and incident responsibilities. When an external model differs from internal business language, an explicit translation boundary is needed so the enterprise's model does not become tightly coupled to the vendor's structure.

## 3. Matching Subdomain Types with Implementation Strategies

### Core Subdomain: Own the Differentiating Capability

For a core subdomain, the first question is not "is there an off-the-shelf product?"—it is "which knowledge and decisions must the enterprise own to preserve competitive advantage?" If the edge lies in algorithms, rules, resource allocation, or unique experience, the enterprise typically needs to build and maintain that model itself.

Building allows the team to test new rules, respond quickly to market shifts, and retain domain knowledge inside the organization. Domain experts can collaborate with developers to refine the domain model, ubiquitous language, and key rules without waiting on a vendor's roadmap.

However, do not build solely because a capability carries the core label. If the enterprise lacks technical capacity, does not yet understand the domain well, or needs an urgent solution, a platform product or partner can support an initial phase. Even then, identify which core knowledge must remain under your control, which data must stay accessible, and what exit conditions enable a future transition.

A commonly effective pattern is building the domain model and core rules in-house while using external services for infrastructure or commodity tasks. For example, an enterprise decides how to rank products and calculate offers itself, while using a cloud platform, analytics tools, or a notification service.

### Supporting Subdomain: Choose by Degree of Specificity

Supporting subdomains must run reliably for the business to function, though they do not need to create competitive advantage on their own. If workflows align closely with market standards, an off-the-shelf solution can cut costs and save time. If internal regulations, cross-department workflows, or unique operations apply, building a small custom solution can make more sense than heavily customizing a large suite.

Teams should separate workflow steps that truly create value from habits or workarounds left over from legacy systems. Not every user request is an unchangeable business constraint. Workshops with domain experts can remove redundant steps, harmonize workflows, and narrow the scope requiring custom development.

A supporting subdomain can also use a hybrid approach: buy a standard HR product, then build a small service connecting shift schedules to a specialized staffing rule. The custom portion must stay well scoped and avoid duplicating functions the bought product already handles well.

### Generic Subdomain: Leverage Commodity Solutions

For a generic subdomain, an enterprise rarely gains commensurate advantage by rebuilding an already-commonplace solution. Buying a service or using an off-the-shelf product lets teams focus on strategic capabilities.

Before choosing, still verify that the product meets legal, security, operational, and integration requirements. A seemingly generic capability such as identity, payments, taxes, or recordkeeping can carry very different regulations across countries, industries, and transaction types. "Generic" does not mean unimportant or ungoverned.

If no suitable product exists, you can adopt a proven open-source library or solution, engage a partner, or build a minimal implementation. Decisions must evaluate ongoing maintenance and long-term support capacity, not just upfront cost.

### Initial Guidance Matrix

| Subdomain Type | Build | Buy | Integrate |
|---|---|---|---|
| Core | Often preferred for differentiating rules and knowledge | Consider when product acts purely as foundation or strategic limits are acceptable | Use auxiliary services while protecting core model and decision authority |
| Supporting | Suitable when workflow has significant specifics or market products fit poorly | Suitable when workflow is near market standard and product configures well | Suitable for connecting specialized tools into internal workflows |
| Generic | Build only for special requirements or when no suitable solution exists | Often first option to consider if product meets requirements | Often required to bring bought capabilities into internal workflows and models |

This matrix only provides a starting point for discussion. Final decisions must rest on evidence regarding strategy, fit, total cost, and risk for each option.

## 4. Evaluation Criteria Before Deciding

### Strategic Impact

Assess whether the capability creates differentiation for customers, revenue, cost, operational speed, or adaptability. If the capability is part of your competitive edge, the enterprise must retain the ability to shape its model and roadmap. If it simply supports operations in a standard way, heavy custom investment may not pay off.

### Domain Model Fit

Compare real-world rules and terminology against the model a product provides. Check standard flows, exceptions, decision authority, states, and business invariants. A feature-rich product may still fit poorly if its underlying concepts clash with how the enterprise operates.

In particular, distinguish **configuration** from **customization**. Configuration uses extension points supported by the vendor; customization may require custom code, plugins, or modifying product internals. Deep customization drives up upgrade costs and locks the enterprise into the vendor or implementation partner.

### Complexity and Rate of Change

A workflow with many rules, exceptions, and constantly changing decisions may fit poorly in a closed product. Conversely, a stable, standardized workflow is usually easier to buy. Consider not only current complexity but also expected rate of change under business strategy.

### Organizational Capability and Operability

Building requires teams with business, technical, security, testing, operational, and support skills. Buying still requires people to manage the vendor, configuration, integration, data, and incidents. Neither choice eliminates operational responsibility; they simply divide responsibility between the enterprise and partners differently.

### Total Cost of Ownership (TCO)

Do not compare a one-time build cost against a monthly subscription fee. Estimate total cost over a sufficiently long horizon, such as three to five years, matching the capability's expected lifespan.

| Cost Category | Build | Buy / Integrate |
|---|---|---|
| Initial | Business discovery, design, development, infrastructure, testing | Initial licensing, consulting, configuration, deployment, integration, data migration |
| Recurring | Team salaries, infrastructure, monitoring, security, support, upgrades | Subscriptions, per-transaction fees, support, integration operations, upgrades, customizations |
| On Change | Feature development, model updates, data migrations | Change fees, roadmap limits, version compatibility, API changes, reconfiguration |
| At Exit | System maintenance or handover, data archiving and migration | Contract exit fees, data export, vendor replacement, rewriting integrations, retraining |

A simple estimation formula:

```text
TCO over evaluation period =
    initial implementation cost
  + recurring operational cost
  + change and upgrade cost
  + integration and dependency management cost
  + estimable risk cost
  + switching or exit cost
```

Beyond direct costs, weigh opportunity cost. Team time spent building a commodity feature is time not spent on core subdomains. Conversely, relying on an external product can slow down experiments on key rules. State these impacts explicitly instead of inventing false precision when data is missing.

### Vendor Risk and Exit Capability

For external products, assess vendor stability, SLAs, support, product roadmap, API change cadence, data export capabilities, termination clauses, and replacement alternatives. Check lock-in to proprietary data formats, custom query languages, plugins, or non-portable workflows.

Exit capability does not necessarily mean switching vendors overnight. What matters is knowing the cost, timeline, data to migrate, and affected business areas if you ever have to leave.

### Security, Compliance, and Data Ownership

Identify which data leaves the boundary, where it is stored, who can access it, retention windows, encryption, auditability, and legal obligations. For personal, financial, or regulated industry data, involve security and legal teams under organizational policies.

Clarify who owns the data and which system is the system of record. A vendor may process transactions or store a data copy, yet that does not automatically make their system the authority over all internal business states.

### Integrability and Reliability

Evaluate protocols, APIs, webhooks, messaging, rate limits, authentication mechanisms, status polling, and versioning support. Account for latency, downtime, duplicates, message ordering, retries, timeouts, reconciliation, and recovery when systems lose connectivity.

If a transaction needs synchronous responses, know latency bounds and fallbacks when the service is unavailable. If using asynchronous processing, design intermediate states, tracking mechanisms, and handling for late events. Good integration covers failure scenarios, not just the happy path.

## 5. Protecting Bounded Context Boundaries with External Products

When buying or integrating a solution, the vendor's data model and terminology may differ from internal models. Pulling vendor data types, statuses, and rules straight into your domain model makes swapping products difficult and lets external structures dictate internal business language.

DDD encourages defining explicit bounded context boundaries and how contexts communicate. You can place an Anti-Corruption Layer (ACL) at the boundary to translate external models to internal models and vice versa.

```mermaid
flowchart LR
    A[Core Domain Context] --> B[Application / Integration Boundary]
    B --> C[Anti-Corruption Layer]
    C --> D[External Provider Context]
    D -->|External API / Events| C
    C -->|Translated result| B
```

An ACL can perform tasks such as:

- Translating terminology and data structures between the two models.
- Mapping vendor statuses into statuses meaningful to the internal domain model.
- Validating incoming data and protecting internal business invariants.
- Hiding vendor protocol details, API versions, and error codes.
- Handling retries, timeouts, idempotency, reconciliation, and integration error logging.
- Providing an adapter swap point when changing vendors or connecting another system.

Not every integration needs a heavyweight ACL. If two models align closely, the contract is stable, and risk is low, a thin adapter may suffice. Translation complexity should match the semantic gap and boundary criticality.

### Common Relationships in a Context Map

A Context Map describes relationships between bounded contexts and how models are shared or translated. When integrating an external solution, clarify who defines the contract and who must adapt.

| Relationship | Meaning During Integration | What to Consider |
|---|---|---|
| Customer-Supplier | Supplying context can consider consuming context's needs when evolving contracts | Align priorities, versioning, and change notification mechanisms |
| Conformist | Consuming context adopts the supplier's model | Cuts translation cost yet couples internal model tightly to external party |
| Anti-Corruption Layer | Consuming context translates external model through a protective layer | Higher upfront effort, preserves internal language and rules |
| Open Host Service / Published Language | Supplier publishes stable integration interface and language | Contract must be clear, documented, versioned, and compatibility-governed |
| Shared Kernel | Two contexts share an agreed subset of model or code | Requires strict change governance as changes affect both sides |

These relationship patterns are not a mandatory checklist. Choose the fit based on contract control, model divergence, and cross-party coordination ability.

### Defining Data and State Ownership

Before integrating, answer clearly:

- Which context creates and owns the business data?
- Which system has authority to confirm a completed state?
- Which fields may external parties update?
- When two systems hold conflicting data, what is the reconciliation rule?
- Which events are emitted, can they be duplicated, and how must consumers handle them?
- How is a transaction traced across multiple systems?

For example, a payment provider might return transaction statuses `authorized`, `captured`, or `refunded`. The internal order context should interpret these statuses in its own business language and determine how they affect the order lifecycle. Never let a vendor's status code dictate every order rule automatically.

## 6. Example: Choosing Implementation Approaches for an Online Retailer

Suppose an online retailer has three capabilities to bring onto a new platform: catalog and promotion personalization, warehouse shift management, and transactional notifications.

| Capability | Assumed Classification | Traits to Verify | Likely Suitable Direction |
|---|---|---|---|
| Catalog and promotion personalization | Core | Algorithms and rules directly impact experience, conversion, and sales strategy | Build domain model and core rules in-house; may use external data or compute platforms |
| Warehouse shift management | Supporting | Necessary workflow, may have some custom rules, rarely primary competitive edge | Buy suitable product or build small extension if unique rules are verified |
| Transactional notifications | Generic | Many commodity providers support email, SMS, or push notifications | Buy service and integrate via adapter; manage message content and timing rules internally if business logic |

For personalization, the team must work with domain experts to define customer segmentation rules, product ranking, promotion caps, and exclusions. Those rules form a proprietary domain model, so the enterprise should own them. Analytics platforms or compute services can assist without taking over business decisions.

For shift management, the team should evaluate off-the-shelf products against real workflows. If only standard shift assignment, swaps, and time tracking are needed, buying a product can make sense. If the warehouse assigns staff using specialized rules based on cargo type, throughput capacity, or delivery SLAs, an auxiliary component can connect to an HR product.

For notifications, the team can use a specialized provider. The internal bounded context emits notification requests upon defined business events; an adapter translates requests to the provider's protocol. If the provider changes later, the domain model and order workflow stay insulated from old API details.

These are hypothetical classifications and directions. If strategy, scale, regulations, or operating models shift, re-evaluate rather than copying the example blindly.

## 7. Process for Making Build, Buy, or Integrate Decisions

A sound decision starts from business capability and ends with a testable plan. You can follow these steps:

### Step 1: Describe the Capability and Desired Outcomes

Write clearly whom the capability serves, what problem it solves, what outcomes it creates, and how it ties to business goals. Avoid starting with a product name or a request to buy a specific tool.

### Step 2: Classify the Subdomain

Determine whether the capability is core, supporting, or generic. Record rationale grounded in strategy and value created. If data is lacking, mark the classification as a hypothesis and plan expert verification.

### Step 3: Clarify the Domain Model and Scope

Gather terms, rules, main flows, exceptions, data, and decisions. Identify which bounded context owns the model and which contexts need to exchange information. This prevents evaluating products solely from a feature checklist.

### Step 4: Survey Practical Options

Consider building, buying a product, subscribing to a service, leveraging existing systems, partnering, or combining approaches. For external products, test fit using realistic business scenarios rather than relying solely on demos or feature sheets.

### Step 5: Compare Total Cost, Risk, and Changeability

Evaluate TCO, time to deploy, team capacity, security, legal compliance, reliability, vendor lock-in, and exit cost. State estimation assumptions and evaluation timeframe explicitly.

### Step 6: Design Boundaries and Integration Contracts

When using external systems, define the system of record, data ownership, API or event contracts, translation models, error handling, monitoring, and versioning. Decide whether an ACL or a thin adapter is needed.

### Step 7: Run a Small-Scope Pilot

Execute a proof of concept or pilot using representative scenarios, including failure flows and exceptions. Measure processing latency, accuracy, operational effort, and ease of change. The pilot must answer key risks identified in the decision.

### Step 8: Record the Decision and Review Triggers

Save the choice, rationale, evidence, accountable owner, accepted risks, and triggers that require re-evaluation. A build/buy decision should never become a permanent commitment if strategy or the market changes.

The diagram below summarizes the decision flow:

```mermaid
flowchart TD
    A[Identify business capability] --> B[Classify subdomain]
    B --> C[Clarify domain model and scope]
    C --> D{Creates strategic differentiation?}
    D -->|Yes| E[Prioritize owning knowledge and rules]
    D -->|No| F[Evaluate off-the-shelf solutions]
    E --> G{Adequately served by external product?}
    G -->|No| H[Build core part]
    G -->|Yes| I[Compare build, buy, and hybrid options]
    F --> I
    I --> J[Assess TCO, risk, and exit capability]
    J --> K[Design bounded context and integration contracts]
    K --> L[Test with real scenarios]
    L --> M[Decide and record review triggers]
```

This diagram is merely a discussion aid. In practice, teams can revisit classification or model clarification as new information surfaces.

## 8. Recording Decisions for Future Review

Build/buy/integrate decisions often carry long-term effects on cost, architecture, and organizational capability. Therefore, preserve the rationale and context rather than merely noting the chosen product name.

A decision record may include:

| Field | Content |
|---|---|
| Decision ID | Stable reference identifier |
| Capability / Subdomain | Business area under evaluation and current classification |
| Related Bounded Contexts | Context owning the model and contexts needing integration |
| Selected Approach | Build, buy, integrate, or hybrid option |
| Alternatives Considered | Other options and why they were rejected |
| Evidence | Survey findings, pilots, interviews, quotes, and technical assessments |
| Costs and Benefits | Projected TCO, deployment timeline, opportunity cost, and expected value |
| Risks and Mitigations | Lock-in, security, operations, data, exit capability, and mitigation steps |
| Owner | Business and technical owners responsible |
| Review Triggers | Changes in strategy, cost, product, regulation, or fit |
| Date and Status | Decision date, next review date, and current status |

Sample YAML format:

```yaml
decision:
  id: ADR-024
  capability: "Transactional notifications"
  subdomain_type: "generic"
  bounded_contexts:
    - "Order Management"
    - "Notification"
  selected_approach: "buy-and-integrate"
  rationale:
    - "Email and SMS delivery have many mature market services."
    - "Rules selecting notification timing and content remain owned by the internal domain."
  alternatives:
    - "Build the entire notification delivery service in-house"
    - "Call vendor API directly inside Order Management"
  integration:
    boundary: "Notification adapter"
    data_owner: "Notification context"
    contract: "Internal notification request"
  risks:
    - "Dependency on vendor SLA and rate limits"
    - "API changes may impact the adapter"
  mitigations:
    - "Monitor errors and delivery failure rates"
    - "Store reference IDs for reconciliation"
    - "Assess vendor switching feasibility"
  review_when:
    - "Per-transaction cost exceeds agreed threshold"
    - "Legal requirements or notification channel strategy change"
```

This is an illustrative example, not a mandatory structure. Organizations may use Architecture Decision Records (ADRs), procurement memos, or existing decision-tracking systems, as long as critical information remains traceable and updatable.

## 9. Common Mistakes

- **Assuming core always means building everything in-house:** pinpoint the exact knowledge creating differentiation. Infrastructure, storage, or commodity functions can still use external services.
- **Assuming generic means unimportant:** commodity capabilities can still heavily impact safety, compliance, and business operations. Assess quality and risk like any other capability.
- **Equating subdomain with bounded context:** strategic classification does not automatically determine model or deployment boundaries. Analyze language, rules, and ownership separately.
- **Selecting products by feature count:** abundant features do not guarantee alignment with your domain model. Test real rules and exceptions.
- **Evaluating only on initial purchase price:** ignoring integration, customization, upgrades, operations, and vendor exit skews TCO.
- **Over-customizing external products:** modifying core internals or building heavy custom plugins makes upgrades painful and deepens lock-in.
- **Letting vendor models leak into the domain model:** directly adopting external status codes, data types, and terms makes internal models hard to evolve. Use an appropriate translation boundary.
- **Failing to define the system of record:** allowing multiple systems to mutate states creates conflicting data and painful reconciliation.
- **Testing only the happy path:** skipping timeouts, duplicates, network failures, late events, and recovery leaves integrations unreliable.
- **Never revisiting decisions:** subdomain classifications and product markets evolve. Re-evaluate when clear signals emerge.

## 10. When to Revisit a Choice

An option that once fit well can become unsuitable as context shifts. Signals that should trigger re-evaluation include:

- The capability begins directly affecting competitive advantage or customer experience.
- Business rules change frequently and the external product cannot keep pace.
- Subscription, per-transaction, or customization costs exceed projections.
- The vendor alters SLAs, APIs, terms, data policies, or product roadmap.
- Integration error rates, latency, or recovery times jeopardize business commitments.
- The enterprise expands into new markets with different legal requirements or workflows.
- Internal teams acquire new capabilities, or a better-fitting replacement product emerges.
- Legacy system usage creates multiple data copies or blurs ownership across bounded contexts.

Re-evaluating does not mean switching immediately. The team may keep the current option, renegotiate terms, trim customizations, add an ACL, or plan a phased migration. Decisions must rest on evidence comparing switching cost against expected benefit.

## 11. Pre-Approval Checklist

Before approving build, buy, or integrate, confirm:

- Have the capability and desired business outcomes been clearly described?
- Is the core, supporting, or generic classification backed by rationale and evidence?
- Has the team distinguished subdomains from bounded contexts?
- Have rules, terminology, exceptions, and data scope been clarified?
- Has an off-the-shelf product been tested against representative business scenarios?
- Does TCO include integration, operations, change, and exit costs?
- Are internal capabilities and operational responsibilities defined?
- Have security, legal, data, and vendor risks been assessed?
- Are the system of record, data ownership, and integration contracts clear?
- Are error handling, reconciliation, monitoring, and versioning mechanisms in place?
- Does the decision have an owner, evidence, and review triggers?

Choosing build, buy, or integrate is not just a development cost-saving exercise. It is how an enterprise decides which knowledge to own directly, which capabilities to leverage from the market, and how systems will coordinate. When decisions rest on subdomain characteristics, sit within explicit bounded context boundaries, and remain open to evidence-based review, architecture stands a real chance of supporting long-term business strategy without unnecessary investments.
