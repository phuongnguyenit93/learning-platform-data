# Core, Supporting, and Generic Subdomains

Domain-Driven Design (DDD) treats business understanding as the foundation for designing software. When exploring a domain, a development team usually discovers that the domain contains several distinct groups of problems. Some determine why customers choose the enterprise; some help the enterprise operate and serve the main problem area; and others are common needs shared across many organizations.

DDD calls these problem groups **subdomains** and classifies them into three types: **Core Subdomain**, **Supporting Subdomain**, and **Generic Subdomain**. This classification helps the enterprise and development team decide where to invest specialized expertise, which parts require deep modeling, and which parts can be simplified or handled with off-the-shelf solutions.

These three types reflect the strategic value of a subdomain to a specific enterprise in a specific context. They are not absolute importance levels, not technical quality tiers, and not a way to divide a system into three architectural layers.

## 1. Domain, Subdomain, and the Role of Classification

### 1.1. A Domain Is the Problem Scope an Enterprise Must Solve

A domain is the sphere of activity and body of knowledge an enterprise must understand to achieve its goals. For example, the domain of an industrial parts distributor might include finding the right replacement parts, managing suppliers, quoting, order processing, delivery, and customer care.

A large domain is usually too broad to model as a single monolith. Different areas have different goals, terminology, rules, and decision-making approaches. Therefore, the domain must be decomposed into subdomains with smaller problem scopes.

### 1.2. A Subdomain Is a Part of the Business Problem

A subdomain is an identifiable area of knowledge and business responsibility within a domain. Each subdomain addresses a relatively distinct group of problems.

For example, at an industrial parts distributor:

- Determining which parts are compatible with a customer's machinery.
- Managing supplier information and relationships.
- Processing quotes and purchase orders.
- Managing user accounts.
- Sending delivery status notifications.

These are groups of business problems. They do not necessarily correspond to a single department, application, or database.

### 1.3. The Three Subdomain Types Answer Strategic Value Questions

Classifying into Core, Supporting, and Generic helps answer:

- Which capabilities create the differentiation that makes customers choose the enterprise?
- Which capabilities are needed to deliver value but are not the main reason customers choose the enterprise?
- Which needs are common, already have standard market solutions, and do not require the enterprise to build a proprietary advantage?

You can visualize this as:

~~~text
DOMAIN: Industrial Parts Distribution
|
+-- CORE: Finding compatible parts and committing supply availability
|
+-- SUPPORTING: Managing supplier data, handling quoting workflows
|
+-- GENERIC: Login, sending emails, basic account management
~~~

This diagram illustrates just one possible classification. Another enterprise in the same industry may have a different strategy and a different classification.

### 1.4. Distinguishing Subdomain from Bounded Context

These two concepts are often mentioned together in DDD strategic design, yet they answer two different questions:

| Concept | Question Answered | Nature |
|---|---|---|
| Subdomain | Which groups of business problems must the enterprise solve? | Problem scope within the domain |
| Bounded Context | Within which boundary are a specific model and language valid? | Boundary of a model in the software solution |

Subdomains belong to the problem space. Bounded Contexts belong to the solution space. Identifying subdomains helps clarify the structure of the business; defining bounded contexts helps organize models and source code so that terms and rules do not conflict.

One subdomain may be implemented by one or more bounded contexts. One bounded context may also span a broad business scope depending on how models are organized. Never enforce a mechanical rule that every subdomain must map to exactly one bounded context.

The Core, Supporting, or Generic classification applies to subdomains. A bounded context may contain a model serving a subdomain, but the concept of a bounded context itself is not a fourth type of subdomain.

## 2. Core Subdomain

### 2.1. Definition

A Core Subdomain is the part of the business that creates the enterprise's competitive advantage or key differentiating capability. It is usually where the knowledge, rules, algorithms, experience, or way of working reside that give the enterprise's products and services distinctive value.

Customers may choose the enterprise because of this capability. Competitors find it difficult to copy completely because it rests on data, experience, processes, relationships, or knowledge accumulated over a long period.

Examples:

- A recruiting platform whose candidate-to-job matching algorithm and process yield better outcomes than competitors.
- A logistics company capable of optimizing delivery routes based on cargo characteristics, terrain, and time commitments.
- An insurance company with specialized risk-assessment capabilities for a particular customer segment.
- A parts distributor with expertise in identifying compatible replacement parts across many machine generations, even when manufacturer data is incomplete.

### 2.2. Signs for Identification

A subdomain may be Core if several of the following signs appear:

**Creates market differentiation.** This capability visibly influences why customers choose the enterprise, their satisfaction, conversion rate, retention, or the price the enterprise can charge.

**Tied to strategic objectives.** Leadership treats this capability as a central part of growth plans, product positioning, or competitive strategy.

**Contains proprietary knowledge.** Rules and decisions depend on accumulated insight, proprietary data, expert experience, or operational practices that competitors cannot quickly replicate.

**Requires change to adapt.** As the market, customers, or competitors evolve, the enterprise must continuously refine this capability.

**Hard to replace with a standard product.** An off-the-shelf solution might provide basic functionality but cannot capture the logic that creates unique advantage.

Not all signs need to be present. Treat them as evidence for discussion with domain experts and strategy owners.

### 2.3. Example: Identifying Compatible Replacement Parts

Suppose a distributor supplies parts to factories. Customers rarely ask only "do you have part code X?"—they also need to know whether that part can safely replace a component in their existing equipment.

The expert team might rely on:

- Equipment manufacturer and model line.
- Equipment version or year of manufacture.
- Technical specifications and operating conditions.
- Compatibility relationships among part codes.
- Limitations during replacement.
- Experience from previous installations.

If the enterprise has better compatibility knowledge than competitors, it can recommend the right product, reduce downtime, and increase reliability. This capability can be a Core Subdomain because it directly creates the reason customers choose the distributor.

Simple part-code lookup functionality by itself is not necessarily Core. The core value lies in the ability to reach context-appropriate conclusions along with the rules and evidence supporting those conclusions.

### 2.4. How to Invest in a Core Subdomain

The enterprise should dedicate business experts, strong engineers, and continuous improvement time to the core subdomain. The development team needs to understand the rules deeply rather than merely turning existing forms into screens and APIs.

Approaches that generally fit well:

- Working directly and regularly with domain experts.
- Building a Ubiquitous Language for the model's scope.
- Designing models that express key concepts, decisions, and rules.
- Developing in short iterations, validating against real business scenarios.
- Preserving the ability to evolve core logic as strategy or the market changes.
- Protecting differentiating knowledge through appropriate management of data, rules, and access control.

A Core Subdomain usually merits custom software investment when that solution helps the enterprise maintain or grow its competitive advantage. However, "Core" does not mean writing every supporting library, infrastructure piece, or technical utility in-house.

## 3. Supporting Subdomain

### 3.1. Definition

A Supporting Subdomain is a part of the business necessary for the enterprise to operate and enable the Core Subdomain to create value. It often contains enterprise-specific rules, yet on its own it does not create significant competitive differentiation.

Without supporting subdomains, core operations may be disrupted or become inefficient. However, doing this subdomain well is rarely the primary reason customers choose the enterprise over competitors.

Examples:

- Onboarding and verifying supplier profiles according to internal policies.
- Managing customer support requests in an organization-specific workflow.
- Coordinating internal tasks between sales and warehouse teams.
- Managing a custom approval workflow serving sales operations.

### 3.2. Signs for Identification

**Necessary for business operations.** If removed, core workflows face obstacles, higher costs, or cannot function fully.

**Has custom logic but little differentiation.** Rules may be specific to the enterprise, yet customers rarely choose a provider solely for this capability.

**Can be simplified.** Many steps can be standardized, variants reduced, or replaced with less complex operational workflows.

**Does not require top-tier competitive investment.** The enterprise still needs appropriate quality, but not the heavy R&D resources devoted to a Core Subdomain.

### 3.3. Example: Managing Supplier Profiles

A parts distributor needs to collect supplier information, verify records, store documents, track partnership status, and route approval requests to authorized personnel.

This process may contain custom rules:

- Required document types by supplier category.
- Who holds approval authority.
- Conditions for transitioning a supplier to active status.
- When profiles must be reviewed again.
- How to handle expired certificates.

This is meaningful business logic that cannot be ignored. However, if competitors across the industry have similar supplier management workflows, building a heavily differentiated custom system for this process may not deliver commensurate value.

### 3.4. How to Handle a Supporting Subdomain

The goal is to meet actual business needs at reasonable cost and complexity.

Consider:

- Using standard processes and limiting unnecessary exceptions.
- Reusing internal platforms or components where appropriate.
- Buying a specialized solution when a product fits well.
- Building small custom parts in-house if the process has genuine specifics.
- Keeping the model clear enough to protect critical rules and data.
- Creating stable integration interfaces with the Core Subdomain.

Supporting does not mean sloppy. A flawed supporting workflow can corrupt core data or prevent staff from serving customers. Investment must match its impact and risk.

## 4. Generic Subdomain

### 4.1. Definition

A Generic Subdomain is a common problem group encountered by many enterprises for which standard market solutions usually already exist. An enterprise rarely gains meaningful competitive advantage by re-building these functions from scratch.

Examples:

- Standard user authentication.
- Sending notification emails or messages.
- Basic work schedule management.
- Payment processing via popular service providers.
- Standard accounting or HR administration functions, depending on enterprise scope and strategy.

Generic does not mean unimportant or risk-free. An authentication, payment, or accounting service can heavily affect operations. "Generic" describes the level of strategic differentiation and the feasibility of buying or adopting a common solution—it does not allow neglecting quality, security, or compliance.

### 4.2. Signs for Identification

**Many organizations share the same need.** The problem is not unique to the enterprise under study.

**Standardized solutions exist.** Workflows, protocols, or market products are relatively mature.

**Not a primary differentiating capability.** Customers expect the function to work properly, but seldom pick an enterprise solely for how it implements it.

**In-house development costs are hard to justify.** Rebuilding consumes time and resources without producing proportionate competitive advantage.

### 4.3. Example: Account Authentication

A B2B platform needs users to sign in, sign out, reset passwords, and manage sessions. This is a common need. Unless the enterprise has specialized authentication requirements that create unique advantage, using an identity provider or standard solution is likely wiser than building everything in-house.

Even when using an off-the-shelf service, the enterprise still needs to define:

- Who is allowed to access which systems.
- Where business roles and permissions are managed.
- How locked accounts or departing employees are handled.
- How data is protected and security requirements are met.
- How to handle outages when the authentication provider is unavailable.

A provider can solve identity verification, but it does not automatically understand the enterprise's custom business permissions. Clearly separate the commodity capability provided externally from policies belonging to the enterprise's domain.

### 4.4. How to Handle a Generic Subdomain

Common options:

- Buy or subscribe to an off-the-shelf service.
- Use a standard product or SaaS.
- Integrate a proven library or platform.
- Adopt standard processes rather than over-customizing.
- Limit custom code around the external solution.
- Design integration so providers can be swapped when needed.

Do not build a massive system just because the engineering team wants control over everything. Conversely, do not pick an off-the-shelf solution mechanically. Evaluate long-term cost, security, compliance, integrability, vendor lock-in, and outage impact.

## 5. Comparing the Three Subdomain Types

| Criterion | Core | Supporting | Generic |
|---|---|---|---|
| Strategic value | Creates primary competitive advantage | Supports core capabilities | Little or no differentiation |
| Relationship with customers | Can be why customers choose you | Enables good service delivery | Usually a baseline expectation |
| Business knowledge | Unique, accumulated, hard to copy | Enterprise-specific | Common, can be standardized |
| Differentiation investment | High | Sufficient for business needs | Prioritizes efficiency and standards |
| Commonly considered solution path | Build in-house and continuously improve | Simplify, moderate customization, or buy | Buy, subscribe, use standard products |
| Modeling depth | Deep into value-creating rules | Clear enough for business logic and integration | Focused on contracts, configuration, and integration |
| Strategic question | What makes customers choose us? | What keeps core capabilities running? | Is there a reliable commodity solution? |

Do not use this table as an automated scoring formula. One subdomain may exhibit characteristics of more than one type. What matters is discussing strategic value, evidence, and investment decisions.

## 6. Classification Example in a Parts Distribution Enterprise

Suppose Enterprise A distributes industrial parts to factories. It competes by accurately identifying replacement parts and providing reliable supply commitments. Customers value reduced search time, fewer ordering mistakes, and minimized machine downtime.

The domain might be decomposed as follows:

| Subdomain | Business Problem | Assumed Classification | Rationale |
|---|---|---|---|
| Part Compatibility | Determining parts suited to equipment and operating conditions | Core | Deep expertise creating customer differentiation |
| Supply Availability Commitment | Combining stock, lead times, and reliability to make delivery promises | Core | Directly impacts trust and purchasing decisions |
| Supplier Profile Management | Collecting, verifying, and approving profiles | Supporting | Necessary for operations but creates little differentiation |
| Internal Quote Request Handling | Routing requests, tracking approvals, and responding | Supporting | Has internal workflow rules but can be standardized |
| Account Authentication | Sign-in, password reset, session management | Generic | Common need with standard solutions |
| Email Notifications | Sending confirmations and status updates | Generic | Commodity infrastructure, not a competitive advantage |

The table above is a hypothesis based on the stated strategy. If Enterprise A competed mainly through supplier financing services, a capability currently listed as Supporting could become Core. If the enterprise invested heavily in a proprietary customer communication platform, part of the notification capability might carry distinct strategic value. Classification must follow actual strategy, not feature names.

### 6.1. Tracing a Customer Request

A customer submits a request to find a replacement part for an industrial machine in service for many years.

1. The system authenticates the submitter's account. This may be a Generic Subdomain.
2. The request is logged and routed to an assigned specialist. This coordination workflow may be a Supporting Subdomain.
3. An expert cross-references machine model, specifications, and replacement history to identify suitable parts. This may be a Core Subdomain.
4. The system checks inventory and lead times to make a supply commitment. If this is a differentiating capability, it may also belong to Core.
5. The system sends an email notification to the customer. This is typically a Generic Subdomain.

The workflow shows that a single transaction can cross multiple different subdomains. A customer-facing feature does not necessarily belong to the same type as the rest of the process.

## 7. Process for Determining Subdomain Types

Good classification combines business understanding, strategy, and real evidence. You can proceed through the following steps.

### Step 1: Define Goals and Domain

Clarify which customer segments the enterprise serves, what problems it solves, and what outcomes it aims to achieve. If the domain scope is unclear, assessing whether a subdomain creates differentiation lacks grounding.

Guiding questions:

- What problem do customers hire or buy the product to solve?
- What capability does the enterprise want to be known for in the market?
- Which outcomes determine strategic success?
- Is the enterprise competing on price, speed, quality, reliability, or specialized expertise?

### Step 2: Decompose the Domain into Subdomains

Meet with experts and frontline practitioners to identify problem groups. You can start with a business capability map, process diagrams, or lists of responsibilities.

Name subdomains in business language, describing purpose and scope. Avoid dividing by screens, database tables, technical services, or current organization charts.

### Step 3: Identify Differentiating Capabilities

For each subdomain, ask:

- Do customers notice a difference when the enterprise executes this area better than competitors?
- Does this area influence why customers choose or keep using the service?
- Can competitors easily buy or copy an equivalent capability?
- What knowledge or data gives the enterprise an edge?
- Does future strategy depend on improving this subdomain?

Answers backed by strong evidence of strategic differentiation point to a Core Subdomain.

### Step 4: Identify Supporting and Generic Areas

For subdomains that are not Core, continue asking:

- Without this capability, how are core operations affected?
- Are the rules unique to the enterprise or common across many organizations?
- Is there a standard product that solves the problem well?
- Which parts need customization to fit unique workflows?
- What are the total cost of ownership and risks of an off-the-shelf solution?

Subdomains with custom supporting logic that do not create differentiation usually fit Supporting. Subdomains with common needs and suitable standard solutions can be Generic.

### Step 5: Record Evidence and Confidence Level

Do not classify based solely on one person's intuition. Record the rationale, who confirmed it, and the supporting evidence.

For example, the claim "finding compatible parts is Core" can be supported by:

- Customer interviews showing this is why they choose the enterprise.
- Data showing requests with compatibility consulting have higher conversion rates.
- Experts explaining knowledge accumulated over many years.
- Competitors not yet delivering comparable results.
- Product roadmap designating this capability a strategic priority.

If evidence is insufficient, record the status as a hypothesis and plan verification.

### Step 6: Validate with Stakeholders

Discuss the findings with product leadership, domain experts, architects, and operations representatives. Each group sees a different slice of value and cost.

When disagreements arise, examine which conditions or goals differ. A capability might be Core for one business unit's strategy yet only Generic for another.

### Step 7: Turn Results into Investment Decisions

Classification is only useful when it leads to concrete decisions:

- Which team must own the knowledge and model?
- Which parts need long-term development investment?
- Which parts can be standardized?
- Which parts should be bought or rented?
- What are the integration boundaries and responsibilities between teams?
- Which risks must be managed when relying on a vendor?

## 8. Impact of Classification on Design and Development Organization

### 8.1. For Core Subdomains

Core needs teams with deep business understanding and authority to evolve the model. Domain experts should regularly participate in rule discovery, example evaluation, and verification of software behavior.

Design should highlight key concepts and rules. The development team should prioritize testing decisions that affect competitive advantage while keeping core logic from scattering across hard-to-control systems.

Core is usually where investing in a rich domain model pays off if the business has complex rules and behavior. However, not every Core Subdomain needs the same level of technical complexity. The model must reflect the real problem.

### 8.2. For Supporting Subdomains

Supporting needs a model sufficient to represent custom rules, states, and responsibilities. You can pick simple, low-customization, easy-to-maintain solutions.

If a supporting workflow has many exceptions due to internal organization habits, examine whether those exceptions are truly necessary or whether the process can be changed. Simplifying the business process sometimes delivers more value than adding technical layers.

### 8.3. For Generic Subdomains

Generic usually fits standard products, libraries, SaaS services, or third-party systems. The development team focuses on integration, configuration, data exchange, and incident handling.

Avoid over-customizing a standard product if customization makes upgrades and vendor replacement difficult. If enterprise-specific logic exists, keep that logic in a model within the appropriate business scope rather than cramming everything into the Generic product.

### 8.4. Classification Allocates Effort, Not Quality Governance

Core, Supporting, and Generic do not create three levels of software quality. Every subdomain still requires security, reliability, operability, and data accuracy commensurate with its risk.

A Generic payment service can still have very high operational criticality. The enterprise must have monitoring, reconciliation, error handling, and recovery plans. Likewise, a Supporting workflow may face strict compliance requirements.

Classification helps decide where to differentiate and where to leverage standards. It does not excuse neglecting technical and operational responsibilities.

## 9. Relationships Among Subdomain, Bounded Context, and Context Map

After understanding subdomains and their strategic levels, the development team can proceed to identify appropriate bounded contexts for each model.

For example, the parts distributor might have these bounded contexts:

- **Product Compatibility:** models equipment, specifications, and compatibility rules.
- **Supplier Management:** models profiles, statuses, and collaboration terms with suppliers.
- **Identity Access:** manages user identities and authentication.
- **Order Fulfillment:** models order intake, processing, and fulfillment commitments.

The names and boundaries above are examples only. They must be verified against actual language, rules, and responsibilities.

Key points to keep in mind:

- A Core Subdomain may be implemented across multiple bounded contexts if distinct models and responsibilities exist.
- A bounded context needs a consistent language and model; do not merge concepts with different meanings merely to reduce the number of services.
- A Generic Subdomain can often be satisfied by an external system, yet you still need to define how that system interacts with internal models.
- A Context Map describes relationships and integration between bounded contexts; it is not a Core/Supporting/Generic classification map.

When an external bounded context exposes a model that clashes with internal language, the team may need an Anti-Corruption Layer to translate and protect its domain model. That is a model-to-model integration decision, not a mandatory rule for every Generic Subdomain.

## 10. Classifications Can Change Over Time

A subdomain does not carry the Core, Supporting, or Generic label forever. Strategy, markets, technology, and internal capabilities can shift.

**Supporting becomes Core.** The enterprise begins competing through specialized after-sales service. Warranty handling and failure-prediction capabilities that once merely supported sales now become the reason customers choose the enterprise.

**Generic becomes Core.** A once-common capability can be turned into an advantage through unique data, workflows, or execution. For example, standard payment operations could be extended into a specialized financing model for an industry.

**Core becomes less differentiating.** When standard technology or services make a formerly proprietary capability commonplace, the enterprise can reduce custom investment and focus on new capabilities.

Therefore, review classifications when:

- Business strategy changes.
- The enterprise enters a new customer segment.
- Competitors attain equivalent capabilities.
- A new standard product emerges.
- Technology changes implementation cost and feasibility.
- Customer data shows that buying criteria have shifted.

## 11. Common Mistakes

### Confusing Core with the Part Having the Most Features

Feature count or codebase size does not determine strategic value. A small rule that determines advisory quality can be the core area.

### Confusing Core with Direct Revenue Generation

A capability might not collect revenue directly yet still be the reason customers trust and buy the product. Conversely, a revenue-collecting workflow may just be standard business logic.

### Treating Everything Important as Core

Many subdomains are critical to operations without creating competitive differentiation. If everything is labeled Core, the enterprise loses the ability to prioritize investment.

### Treating Generic as Unimportant

A commodity solution can still cause major damage if it goes down, leaks data, or processes incorrectly. Manage risk and quality according to real impact.

### Classifying by Department or Existing System

One department can handle multiple subdomains of different types. A legacy application can also contain both Core and Generic logic. Classify by business problem and value, not by org chart or software name.

### Assuming Every Generic Subdomain Must Be Bought

An off-the-shelf product might fail legal, security, integration, or long-term cost requirements. Compare total cost of ownership and risks before deciding.

### Trying to Classify Too Early

Before understanding customers, strategy, and business rules, Core or Supporting labels are just guesses. Record hypotheses, seek evidence, and adjust as understanding improves.

### Equating Subdomain Type with Technical Complexity

A Generic Subdomain can have hard technical requirements. A Core Subdomain can have simple functional pieces. Strategic value and technical complexity are two separate axes of evaluation.

## 12. Documentation Template and Classification Exercise

### 12.1. Subdomain Documentation Template

You can use the following table during domain discovery sessions:

| Field | What to Record |
|---|---|
| Subdomain Name | Business name used by domain experts |
| Goal | Problem the subdomain solves |
| Scope | Key inputs, outcomes, and responsibilities |
| Customers / Stakeholders | Who receives value or is impacted? |
| Key Rules | Important decisions and conditions |
| Strategic Value | Why the subdomain matters to the enterprise? |
| Competitive Differentiation | Which capability makes the enterprise better than competitors? |
| Market Solutions | Are there standard products that meet the need? |
| Current Classification | Core / Supporting / Generic / Insufficient evidence |
| Evidence | Data, interviews, strategic decisions |
| Confidence Level | Confirmed / Hypothesis / Needs investigation |
| Investment Decision | Build in-house, standardize, buy, or rent |

### 12.2. Quick Check Questions

For each subdomain, answer in turn:

1. If the enterprise executes this area better than competitors, will customers notice and choose the enterprise for it?
2. Does this capability depend on specialized knowledge or proprietary data?
3. If this capability is removed, is the core part of the enterprise affected?
4. Is there a reliable standard solution on the market?
5. How much improvement investment does the enterprise need here to execute its strategy?

Suggested interpretation:

- If the capability creates clear strategic differentiation, it is a Core candidate.
- If the capability is necessary and has custom rules without creating primary differentiation, it is a Supporting candidate.
- If the need is common and standard solutions fit, it is a Generic candidate.
- If evidence is lacking, keep it unclassified and continue exploring.

This is a guide for discussion, not an automated algorithm replacing enterprise judgment.

### 12.3. Exercise: Classify Subdomains for a Medical Appointment Booking Platform

An enterprise is building a platform to help users find and book appointments at healthcare facilities. The enterprise wants to compete on finding the right specialty, matching suitable clinics to user needs, and reducing missed appointments.

Consider the following problem areas:

- Searching and recommending suitable clinics.
- Managing available slots and booking conditions for each clinic.
- Managing clinic profiles and contact information.
- Authenticating user accounts.
- Sending appointment reminder emails or messages.
- Managing internal invoicing and reporting.

Classify each subdomain yourself as Core, Supporting, or Generic. For each choice, explain:

- Does the capability create differentiation for customers?
- Does it directly support the competitive objective?
- Can a standard solution satisfy it?
- Should the enterprise build in-house, standardize, or buy a service?
- What additional evidence is needed before finalizing the classification?

There is no single fixed answer for every platform. If the enterprise competes on clinic recommendation quality, suitable search capability may be Core. If the enterprise competes on accurate real-time slot synchronization, schedule management may also be Core. If the enterprise merely uses a common email service, sending emails is usually Generic.

### 12.4. Reference Answers for the Scenario

| Subdomain | Reference Classification | Rationale |
|---|---|---|
| Clinic Search and Recommendation | Core | Likely a direct differentiating capability under the stated strategy |
| Slot Availability and Booking Rules | Core or Supporting | Depends on whether accuracy and sync are a primary edge or merely a supporting capability |
| Clinic Profile Management | Supporting | Needed for operations and maintaining service data |
| Account Authentication | Generic | Common need with standard solutions |
| Appointment Reminder Notifications | Generic or Supporting | Basic messaging is Generic; custom reminder logic could belong to Supporting |
| Internal Invoicing and Reporting | Supporting or Generic | Depends on custom financial rules and suitability of standard products |

The key takeaway of the exercise is justifying choices with strategy and evidence. A feature name does not determine subdomain type by itself.

## Conclusion

Core, Supporting, and Generic Subdomains classify business problem groups by their strategic value to the enterprise. Core creates competitive differentiation and merits deep expertise investment. Supporting keeps core capabilities operating effectively with reasonable customization. Generic addresses common needs that the enterprise can typically satisfy with off-the-shelf products or standards.

In DDD, classification does not stop at attaching labels. The outcome must help the enterprise decide where to retain and grow knowledge, where to simplify, where to buy solutions, and how to organize models and integration boundaries. When strategy shifts, classifications must also be revisited so software design continues serving business goals effectively.
