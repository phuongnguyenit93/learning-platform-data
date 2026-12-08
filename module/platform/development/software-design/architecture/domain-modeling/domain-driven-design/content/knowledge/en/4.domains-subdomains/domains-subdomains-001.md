# Domain and Subdomain

In Domain-Driven Design (DDD), a **domain** is the business area that software is built to serve; a **subdomain** is a part of the business with its own scope and responsibilities inside that domain. Decomposing a domain into subdomains helps the development team understand what the enterprise does, which parts create competitive advantage, and which parts can use commodity solutions.

This is a **strategic design** activity. The team explores and organizes its understanding of the problem space before deciding how to structure models and software in the solution space. A subdomain therefore describes how the enterprise divides its business capabilities; it does not automatically correspond to a service, module, database, or bounded context.

## 1. What Is a Domain?

A **domain** is the sphere of activity, knowledge, rules, and problems that an organization focuses on and builds software to support. A domain can be broad, such as e-commerce, banking, logistics, insurance, or online education. Within the scope of a single product, a domain can also be scoped to a specific goal, such as managing student learning and assessment results.

A domain encompasses several interconnected aspects:

- **Goals and value:** What value does the organization want to create for customers, users, or partners?
- **Business activities:** Which capabilities and processes does the organization perform to create that value?
- **Rules and policies:** Which conditions govern decisions, actions, and exceptions?
- **Roles and responsibilities:** Which individuals, teams, or organizations participate?
- **Terminology and specialized knowledge:** Which concepts carry specific meaning in this field?
- **Constraints:** Which legal regulations, contracts, existing technologies, and operational conditions affect activities?

For example, the domain of an online education platform might include admissions, course organization, content management, enrollment, learning, assessment, certification, and fee collection. This is the overall picture of business operations, not yet the structure of software components.

### 1.1. A Domain Is Not Synonymous with an Application or an Organization

A domain can be supported by multiple applications and systems. Conversely, a single application can support multiple domains or different parts of the business. Department structure is also not a reliable way to decompose a domain: one department may participate in multiple subdomains, and one subdomain may require coordination across multiple departments.

For instance, the course enrollment process might involve the advisory team, the finance department, and the academic operations team. Even though responsibilities are spread across three departments, the enterprise still has a single business capability related to managing enrollment. Conversely, the finance department might handle fee collection, refunds, and reconciliation; these are capabilities with different rules even though the same department executes them.

When exploring a domain, start from business goals, activities, rules, and value. Organization charts, existing systems, and data structures are reference inputs, not default boundaries.

## 2. What Is a Subdomain?

A **subdomain** is a part of a domain that focuses on a distinct group of business problems or capabilities. Dividing a domain into subdomains helps reduce complexity: instead of trying to understand the entire enterprise as a single monolith, the team can study each part, identify the required domain expertise, and recognize the relationships among them.

A subdomain typically has:

- An explainable business purpose.
- A relatively cohesive group of related activities and rules.
- Terminology and specialized knowledge recognizable by stakeholders.
- Inputs, outputs, decisions, or outcomes meaningful to other parts of the business.
- People knowledgeable about the business who can explain how it operates.

A subdomain is a concept in the **problem space**. It tells us what kinds of problems the enterprise needs to solve. The team can identify subdomains even before any software exists, before choosing technology, and before deciding on an implementation approach.

### 2.1. Example: Decomposing an Online Education Domain

Suppose an enterprise provides an online learning platform for individuals and organizations. The domain might initially be decomposed as follows:

| Subdomain | Key Business Problem or Capability |
|---|---|
| Program and Course Management | Structuring courses, program versions, and information provided to learners |
| Learning Content Management | Creating, editing, organizing, and publishing lessons, videos, and materials |
| Enrollment | Determining eligibility, registering learners into courses, and handling enrollment changes |
| Learning | Tracking learning activities, progress, deadlines, and completion status |
| Assessment | Administering tests, grading, handling attempts, and determining results |
| Payment and Refunds | Collecting fees, confirming transactions, issuing refunds, and handling financial cases |
| Certification | Checking eligibility, issuing, and verifying completion certificates |
| Identity and Access Management | Authenticating users and controlling access permissions |

This list is an initial decomposition hypothesis to start discussion. Another enterprise might merge or split some parts depending on its business model, rules, and level of complexity. For example, a live training organization might consider class scheduling and instructor assignment important subdomains; a self-paced learning platform might not need them.

## 3. Why Decompose a Domain?

A real-world domain contains many rules, roles, data, and goals. If everything is treated as a unified whole, the team easily ends up with an oversized model, ambiguous terminology, and tightly coupled components. Decomposing into subdomains brings several benefits.

**Clarifying the scope of understanding.** Each subdomain helps the team pinpoint a specific business topic to study, experts to consult, and questions to answer.

**Recognizing strategic value.** The team can distinguish capabilities that create competitive advantage from supporting capabilities or common capabilities available on the market. This helps the enterprise decide where to invest expertise and where to buy or adopt off-the-shelf solutions.

**Managing complexity.** Instead of building one massive model with many unrelated concepts, the team can understand each part and how they exchange information.

**Establishing a foundation for bounded contexts.** Once the team understands the subdomains and their rules, it has a stronger basis for defining model boundaries in the solution, ubiquitous language, and the responsibilities of each bounded context.

**Supporting prioritization and team organization.** Domain decomposition clarifies which parts need domain experts, which capabilities can use external services, and which dependencies require coordination. This informs the product roadmap and development organization.

Decomposition is not about creating as many subdomains as possible. A useful split must make the business easier to understand and support better decision-making. If the divided parts have no clear purpose and no distinct rules or responsibilities, the team may have split them too finely.

## 4. Three Types of Subdomains in DDD

DDD typically classifies subdomains into three groups: **Core Domain**, **Supporting Subdomain**, and **Generic Subdomain**. This classification reflects the strategic importance and degree of differentiation of a capability for the enterprise.

**Core Domain:** The part of the business that creates competitive advantage or significant differentiating value. The enterprise needs deep understanding, control, and strong capability investment in this area.

**Supporting Subdomain:** A part of the business needed for the enterprise to operate and support the core domain, though it does not create significant differentiating advantage on its own.

**Generic Subdomain:** A common part of the business that is not a differentiating capability for the enterprise and can typically be solved with standard products, services, or solutions.

### 4.1. Core Domain

A **Core Domain** is the part of the business that plays a decisive role in creating the enterprise's competitive advantage or differentiating value. This is where the organization must develop deep domain expertise and a model aligned with its strategy.

Common characteristics:

- Directly tied to why customers choose the enterprise over competitors.
- Contains rules, decisions, or capabilities that are difficult to replicate.
- Has significant impact on revenue, service quality, efficiency, or competitive positioning.
- Requires regular involvement from domain experts and deep business understanding from the development team.
- Is usually worth investing in design, experimentation, and continuous improvement.

For example, on an online learning platform specializing in personalized learning paths for each learner, the capability to assess proficiency and recommend learning paths may be the core domain. Another provider might differentiate through interactive live classroom delivery, in which case class operations and instructor coordination may be the core domain.

There is no single list of core domains that holds true for every enterprise in the same industry. A core domain is determined by strategy and how the enterprise differentiates itself. If a capability that once provided an advantage becomes a common industry standard, its strategic role may change.

**Design implications:** Prioritize domain experts' time, invest in a high-quality domain model, retain control over differentiating decisions, and avoid letting the core be dictated by a generic model that does not reflect your unique strategy.

### 4.2. Supporting Subdomain

A **Supporting Subdomain** is a part of the business necessary for the core domain and the enterprise to operate, but it does not create standout competitive advantage. It may contain organization-specific rules and still require appropriate software, yet it typically does not warrant the same level of research and optimization investment as the core domain.

Common characteristics:

- Supports one or more core capabilities.
- Has custom requirements tailored to how the organization operates.
- Is not the primary reason customers choose the product.
- Can be implemented with straightforward in-house software, configured off-the-shelf solutions, or outsourced services where appropriate.

For example, on the online learning platform above, managing internal leave schedules or procurement approval workflows might be supporting subdomains. Some educational organizations might view classroom management or instructor management as supporting subdomains if those rules are not a primary differentiator.

**Design implications:** Satisfy the required rules and reliability level, keep scope right-sized, and consider reusing or buying a solution. "Supporting" should not be read as "unimportant"; a poorly functioning supporting subdomain can still disrupt the entire service.

### 4.3. Generic Subdomain

A **Generic Subdomain** is a common part of the business encountered by many organizations that typically does not create strategic differentiation. Because the problem is already widely solved, the enterprise can consider adopting commercial products, platforms, libraries, or specialized services.

Common characteristics:

- Similar needs appear across many enterprises or industries.
- Relatively mature standard solutions exist on the market.
- The enterprise has little need to invent differentiating algorithms or rules for this area.
- Primary value usually lies in reliability, cost, integrability, and compliance.

Examples include identity authentication, sending transactional emails, or processing payments through a specialized provider. However, these examples depend on context. A payments company or an organization with a specialized verification process might treat payment processing or verification as its own core domain.

**Design implications:** Favor proven solutions when they meet requirements; focus on integration, security, operations, cost, and vendor lock-in risk. If building in-house, clearly justify the business rationale and benefits over existing solutions.

### 4.4. Comparing the Three Subdomain Types

| Criterion | Core Domain | Supporting Subdomain | Generic Subdomain |
|---|---|---|---|
| Strategic role | Creates differentiation and competitive advantage | Supports core capabilities | Common need, little differentiation |
| Knowledge investment | Very high | Deep enough to meet business needs | Focused on understanding requirements and usage risks |
| Business model | Must closely reflect unique strategy | Can be simplified to fit needs | Can use the solution's standard model |
| Commonly considered implementation | In-house development and control | Lean custom build, configuration, or outsourcing | Buy, subscribe to a service, or use a commodity product |
| Risks to watch | Losing advantage if the model is inadequate | Cost exceeding value delivered | Vendor lock-in, lack of customization, or failure to meet compliance |

These are decision guidelines, not rigid technology rules. A core domain does not necessarily have to build every technical component from scratch; a generic subdomain does not always have to be bought externally. Evaluate actual requirements, lifecycle costs, risks, and team capabilities.

## 5. Classify Subdomains Based on Strategy, Not Feature Names

A feature that sounds important is not necessarily a core domain. Likewise, a common activity is not automatically generic in every organization. Classification must answer the question: **How does this capability contribute to how the enterprise creates value and competes?**

Consider the following aspects:

1. **Differentiation from competitors:** Do customers choose the enterprise because of this capability? Can competitors easily offer the same thing?
2. **Impact on strategy:** Is this capability directly tied to product positioning, business model, or long-term advantage?
3. **Degree of specificity:** Do the rules reflect proprietary knowledge, unique data, or operational practices that are hard to imitate?
4. **Buy or rent feasibility:** Are there standard market products that satisfy the requirements well? Which parts need customization?
5. **Cost and risk:** What costs, dependencies, and risks arise from building in-house, buying, or outsourcing?
6. **Trend over time:** Could this capability become a commodity standard or become a differentiator in the future?

A useful assessment technique is asking business leaders and domain experts to provide evidence for the strategic role of each subdomain. For example, if they say "content management is core," ask how content is curated or structured in a differentiating way, what value customers receive, and what makes it difficult for competitors to copy.

### 5.1. Classifications Can Change

Subdomain classification is not a permanent label. A capability can shift from core to generic as the market standardizes; a supporting capability can become core when enterprise strategy shifts.

For instance, an online learning platform might initially differentiate through an exclusive content library. Once many competitors have similar content, the advantage may shift to progress analytics and learning path personalization. At that point, the enterprise needs to reassess where to invest and where standard services can be used.

Therefore, record the rationale for classification, who confirmed it, and when it was reviewed. When strategy or the market changes, revisit those assumptions.

## 6. How to Identify Domains and Subdomains

There is no single technique that uncovers perfect boundaries. Combine strategic understanding, business capabilities, value streams, rules, and conversations with domain experts.

### 6.1. Start from Enterprise Goals and Value

First, clarify whom the enterprise serves, what value it delivers, and which capabilities it relies on to create that value. Guiding questions include:

- Who are the primary customers or beneficiaries?
- What outcomes do they get from the product or service?
- Which activities directly produce those outcomes?
- Which capabilities set the enterprise apart?
- What happens if a capability is disrupted or performed poorly?

This information keeps the team from decomposing by screen lists or existing system structures.

### 6.2. List Business Capabilities

A **business capability** describes what an organization is able to do, such as managing enrollment, assessing learners, processing payments, or distributing content. Capabilities are typically more stable than organizational charts and specific process steps.

The team can list high-level capabilities, then break down complex ones into smaller parts. Avoid lists that are overly granular like "click the save lesson button" or overly broad like "manage the business." A well-formed capability is usually expressed with a verb and a business object, such as "manage assessment results."

A capability list is one lens for finding subdomains, not an automatic mapping. One subdomain may encompass several related capabilities; one capability may also require deeper analysis if it contains distinct sets of rules.

### 6.3. Trace Value Streams and Business Flows

A **value stream** describes the coordinated steps or activities that produce an outcome needed by a customer or beneficiary. For example, the value stream of an education platform might be: the customer selects a program, the learner enrolls, the learner studies, completes assessments, and receives a certificate.

Look for capabilities used across multiple steps, decision points, handoffs of responsibility, and places where exceptions arise. This reveals which subdomains participate in the value stream and what they depend on.

Do not confuse a process step with a subdomain. One subdomain can support multiple value streams; a single value stream typically spans multiple subdomains.

### 6.4. Talk with Domain Experts

Domain experts can point out rules, exceptions, terminology, and nuances that process diagrams do not capture. Ask about concrete cases:

- What business decisions need to be made?
- Who is responsible, and based on what rules?
- What exceptions commonly occur?
- Which terms carry specialized meaning in this part of the business?
- Which parts can change independently without altering the rules of other parts?
- When an incident occurs, which team is responsible for handling it?

If experts use the same word but describe different rules, note the discrepancy. That may be a sign of separate models or separate subdomains.

### 6.5. Review Existing Data, Policies, and Systems

Business documents, reports, operational data, contracts, and current applications provide evidence of how the business actually operates. Use them to test hypotheses, uncover rules, and identify dependencies.

However, do not treat database tables, existing services, or department names as subdomain boundaries. Those structures often reflect historical decisions or technical constraints, whereas DDD requires understanding business problems and rules first.

## 7. Step-by-Step Domain Decomposition Process

Domain decomposition can be carried out in the following sequence and iterated as new information emerges.

1. **Define the domain:** Describe the field, customers, value, and goals served by the product or organization.
2. **List high-level capabilities:** Record the business capabilities needed to create and sustain value.
3. **Group related capabilities:** Find activities that share a common purpose, rules, knowledge, and outcomes.
4. **Validate with experts:** Verify scope, terminology, exceptions, and actual responsibilities.
5. **Name the subdomains:** Use names that clearly express the business capability or problem, avoiding technology or team names.
6. **Identify relationships:** Record inputs, outputs, events, dependencies, and handoff points between subdomains.
7. **Classify strategically:** Evaluate each subdomain as core, supporting, or generic based on strategy and evidence.
8. **Confirm and record assumptions:** Align the results with stakeholders, note open questions, and plan verification.

You do not need to decompose the entire enterprise down to fine detail from the start. Focus on the part of the domain relevant to the product goal or problem being addressed. As understanding deepens, the team can split, merge, or rename subdomains.

## 8. Comprehensive Example: Decomposing an Online Learning Platform Domain

Suppose an enterprise provides an online learning platform for corporate employees. The differentiator the enterprise wants to build is the ability to identify skill gaps and recommend learning paths tailored to job roles.

### 8.1. Domain and Subdomains

The domain is providing learning and capability development services for organizations and learners. An initial decomposition might include:

| Subdomain | Business Responsibility | Assumed Classification |
|---|---|---|
| Competency Analysis and Path Recommendation | Identifying skill gaps, assessing competencies, and recommending learning paths | Core Domain |
| Learning Progress Management | Tracking learner progress, activities, and completion status | Core or Supporting, depending on strategy |
| Assessment Management | Creating assessments, grading, and determining learning outcomes | Core or Supporting, depending on differentiation |
| Content Management | Organizing, publishing, and maintaining course content | Supporting; could be Core if proprietary content creates advantage |
| Enrollment and Course Assignment | Determining eligibility, registering learners, and assigning programs | Supporting |
| Payment Management | Collecting fees, issuing refunds, and reconciling | Generic if using standard workflows |
| Authentication and Access Management | Verifying identity and controlling access permissions | Generic if no specialized requirements exist |
| Notifications | Sending emails or notifications about learning activities | Generic or Supporting depending on requirements |

The classifications in the table are merely hypotheses based on the stated strategy. The team must ask leadership and domain experts which capabilities genuinely create advantage. For example, if the enterprise owns a proprietary assessment methodology, assessment management could be a core area. If it only uses standard quizzes, this area might be supporting.

### 8.2. Relationships Between Subdomains

Subdomains typically collaborate to deliver a complete outcome. An illustrative flow:

```mermaid
flowchart LR
    A[Organization and Learner Management] --> B[Competency Analysis]
    B --> C[Learning Path Recommendation]
    C --> D[Course Enrollment]
    D --> E[Learning Progress Management]
    E --> F[Assessment Management]
    F --> G[Certification]
    H[Content Management] --> E
    I[Payment] --> D
    J[Notifications] --> D
    J --> E
```

The diagram only depicts selected business relationships at a high level. It does not prescribe API call directions, integration protocols, or deployment structures. Upon deeper analysis, the team must determine precisely what information is exchanged, which events are raised, and which rules belong to each part.

### 8.3. Using Classification to Make Investment Decisions

With the assumed classifications above, the enterprise can:

- Allocate more domain expert time and design effort to competency analysis and learning path recommendation.
- Evaluate whether learning progress management and assessment contain differentiating rules that require in-house control.
- Use an appropriate identity management solution or payment gateway to reduce development effort on commodity parts.
- Build content management just enough to fit the organization's editorial and publishing workflow.
- Monitor dependency risks on generic services, such as vendor portability, data, security, and availability.

The final decision must account for lifecycle cost, team capability, compliance requirements, user experience, and integrability. Subdomain classification helps ask the right investment questions; it does not automatically make build-or-buy decisions.

## 9. Distinguishing Subdomain and Bounded Context

This is one of the easiest points to confuse when learning DDD. **Subdomain** and **Bounded Context** are related, but they belong to two different perspectives.

| Aspect | Subdomain | Bounded Context |
|---|---|---|
| Belongs to | Problem space | Solution space |
| Answers the question | What business parts does the enterprise have? | Which model and language are valid within which boundary? |
| Purpose | Decomposing and understanding the domain | Defining model, language, and responsibility boundaries in the solution |
| Basis for identification | Capabilities, goals, rules, and business knowledge | Consistent model, ubiquitous language, ownership, and implementation approach |
| Relationship to code | Does not require a one-to-one software component | Often reflected in code organization and solution boundaries; concrete implementations may vary |

**A subdomain is not synonymous with a bounded context.** One subdomain may require multiple bounded contexts when there are distinct models, languages, or responsibilities. Conversely, in a simple solution, one bounded context may support most or all of a subdomain.

For example, the "Learning Management" subdomain might contain an individual progress-tracking model and an enterprise outcome-reporting model. The two sides might use the concept of "completed" with different criteria: the learner finishes a learning activity, whereas the corporate client only records completion when a set of mandatory conditions is met. If the rules and language differ enough, the team may need separate bounded contexts or an explicit model boundary between the two views.

Another example: the payment subdomain might be supported by an internal bounded context managing payment state and an external provider service handling transaction processing. The exact split depends on business control, integration, and complexity.

### 9.1. Why Not Map One-to-One Mechanically?

Subdomain boundaries are discovered from the business. Bounded context boundaries are designed to protect the consistency of a model and language. The two boundaries may align closely, but there is no reason they must always match.

If you force every subdomain into one bounded context, the team may create too many technical boundaries or split a model even though its rules remain unified. If you lump multiple subdomains into one large bounded context, the model may accumulate conflicting terms and policies. Use your understanding of subdomains as input, then define context boundaries based on language, models, and responsibilities.

## 10. Relationship to Other Strategic Concepts

Domain decomposition and subdomain classification form the groundwork for subsequent strategic design activities.

**Ubiquitous Language:** Within each bounded context, the team needs a shared vocabulary so domain experts and developers understand the model alike. When analyzing subdomains, note specialized terms and words whose meanings differ across business areas.

**Bounded Context:** After understanding the business parts, the team defines the boundaries within which a consistent model and language hold. This is the transition from understanding the problem to organizing the solution.

**Context Map:** When multiple bounded contexts exist, a context map describes the relationships and coordination patterns between them, such as upstream/downstream, Shared Kernel, Customer-Supplier, Conformist, or Anti-Corruption Layer. Subdomains explain the business rationale behind the contexts, while the context map focuses on relationships between models in the solution.

**Core Domain and Teams:** Identifying the core helps the organization concentrate people with the right knowledge, prioritize investment, and avoid spreading resources evenly across every part of the system.

## 11. Common Mistakes

**Equating a domain with a single system.** A legacy system may span multiple business areas, while one domain may cross multiple applications. Decompose by problems and rules.

**Splitting subdomains by department.** Organizational structure can change and does not always reflect knowledge boundaries. Look for capabilities, goals, and business responsibilities.

**Splitting by database tables or existing services.** These are technical structures that may reflect implementation history. Use them as supporting evidence, not as the deciding criterion.

**Treating every important part as a core domain.** Many capabilities are essential to operate, but only a few create strategic differentiation. Require evidence of value and competitive advantage.

**Treating generic as unimportant.** An authentication or payment service may not create competitive advantage, yet it still heavily impacts security, compliance, and operations. Manage risk and quality appropriately.

**Treating supporting as something that can be done carelessly.** Supporting subdomains still have rules and responsibilities. Simple design means fit for purpose, not neglecting business logic.

**Assuming subdomain types are static.** Changes in strategy and the market can alter a capability's role. Revisit classifications over time.

**Equating a subdomain with a bounded context or a microservice.** A subdomain belongs to the problem space; a bounded context is a model boundary in the solution space; a microservice is a deployment choice. There is no automatic mapping among the three concepts.

**Decomposing too finely too early.** A long list of small activities does not improve domain understanding if they lack distinct rules or responsibilities. Start at the level of meaningful capabilities and split only when evidence warrants it.

## 12. Checklist for Reviewing Decomposition Results

Before using decomposition results as input for bounded contexts, verify:

- Does the domain clearly describe the field, goals, and value the enterprise delivers?
- Does the subdomain list originate from business capabilities and problems?
- Does each subdomain have a purpose, scope, and responsibilities clear enough to explain?
- Have relevant domain experts and stakeholders confirmed the key terms and rules?
- Have relationships, inputs, outputs, and dependencies among subdomains been recorded?
- Is the core, supporting, and generic classification backed by strategic rationale and evidence?
- Has the team documented assumptions, open points, and classifications needing review?
- Are business boundaries being confused with departments, applications, databases, or existing services?
- Does the team understand that subdomains and bounded contexts do not have to map one-to-one?

If some questions cannot be answered yet, go back to discussions with experts or gather more evidence. Domain decomposition is an evolving model of understanding, not a diagram that must be right on the first try.

## 13. Self-Check Questions

1. What does a domain describe, and why is a domain not synonymous with an application?
2. How do subdomains help a development team manage business complexity?
3. What is the fundamental difference between Core Domain, Supporting Subdomain, and Generic Subdomain?
4. Why can a capability such as payment be generic at one enterprise yet core at another?
5. Can an organization chart or current database schema be used to determine subdomains? Why or why not?
6. How do business capabilities and value streams support subdomain discovery?
7. Which two spaces do subdomains and bounded contexts belong to? Why do they not necessarily map one-to-one?
8. When business strategy changes, what can happen to subdomain classifications?

## Conclusion

A domain describes the business field in which an enterprise operates; subdomains divide that field into distinct problem areas and capabilities. Classifying subdomains into core, supporting, and generic helps an organization understand where to invest differentiating expertise, where to support operations, and where to adopt commodity solutions. When validated by goals, rules, capabilities, and domain expert insight, this decomposition provides the foundation for defining bounded contexts and context maps in subsequent strategic design steps.
