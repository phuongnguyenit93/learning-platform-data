# Assessing Complexity, Rate of Change, and Business Value

When decomposing a domain into subdomains, a development team needs to understand how important each business area is, how difficult it is to solve, and how frequently it changes. These three perspectives help the organization decide where to invest domain experts, discovery time, and modeling effort, and which parts can be standardized, bought, or served by off-the-shelf services.

In Domain-Driven Design (DDD), subdomain assessment supports **strategic design**: identifying which capabilities create competitive differentiation, which support operations, and which are common problems suited to generic solutions. A sound assessment also helps the team recognize which domains require deep exploration, which need rapid adaptability, and which should be kept simple.

Three questions must be answered separately:

- **Complexity:** How many rules, states, exceptions, and relationships must be understood to make the right decisions?
- **Rate of change:** How frequently do business needs, policies, rules, and operating practices change?
- **Business value:** How does this capability contribute to organizational goals, customer outcomes, and competitive advantage?

Never collapse these three questions into a single score. A subdomain can be highly complex without creating differentiation; a subdomain with simple rules can still sit at the center of business strategy; a subdomain with low complexity today may change rapidly when the market or business model shifts.

## 1. Grounding the Assessment in the Right Domain and Subdomain Scope

A **domain** is the field of activity an organization must understand and solve to reach its business goals. A **subdomain** is a part of a domain, typically focused on a relatively distinct group of problems or business capabilities.

For example, an e-commerce domain might be decomposed into subdomains:

- Product catalog management.
- Product search and recommendations.
- Pricing and promotions.
- Ordering and checkout.
- Inventory management.
- Fulfillment and delivery.
- Returns and refunds.
- Customer care.

Decomposition boundaries should rest on business problems, responsibilities, and how the organization creates value. Do not assume every department, microservice, database, or group of screens is a subdomain. Organizational structure and technical architecture can provide clues, but they do not define domain structure on their own.

Before scoring, write a short description for each subdomain: what problem it solves, who uses or owns it, what the main inputs and outcomes are, and what falls outside its scope. If two people understand the scope differently, subsequent assessment scores cannot be reliably compared.

## 2. Assessing Business Complexity

Business complexity reflects how difficult it is to understand, decide, and enforce a subdomain's rules. It stems from the inherent problem and business choices, not merely from the technology in use.

A multi-step workflow is not necessarily complex. If every step is linear, rules are clear, and exceptions are few, the workflow can be easy to understand. Conversely, a decision with only a few steps that depends on many conditions, timing, permissions, and exceptions can be highly complex.

### 2.1. Signals That Create Complexity

**Number and interaction of rules**

- How many conditions influence a decision?
- Do rules depend on each other or follow precedence orders?
- Do any rules vary by customer type, product, region, channel, or time?
- Can two rules conflict and require a resolution mechanism?

**Exceptions and edge cases**

- What proportion of cases deviate from the happy path?
- Are there many situations requiring human judgment or approval?
- When data is missing, wrong, or late, how does the business handle it?
- Are there rare cases that cause major consequences?

**States and lifecycle**

- Do business objects have many states and state transitions?
- Are certain transitions allowed only when multiple conditions hold?
- Do any operations need undo, cancellation, retry, or compensation?
- Do timing, deadlines, event ordering, or historical data affect outcomes?

**Number of participants and dependencies**

- How many roles, teams, partners, or systems participate?
- Do the parties have different goals and interpretations?
- Are there handoffs, confirmation waits, or multi-party coordination?
- Which other capabilities are affected by a decision in this subdomain?

**Domain expertise and difficulty of articulation**

- Do rules rely on the experience of a few specialists?
- Is the same term understood differently across groups?
- Are there trade-offs to weigh among cost, speed, quality, and risk?
- Is it hard to explain why a specific case was handled a certain way?

These signals help identify complexity in the business model. Counts of database tables, lines of code, APIs, or integration technologies may reflect technical complexity, but they must not substitute for business analysis. A legacy system may be hard to maintain due to historical technical choices even though its business rules are simple; a complex business problem might currently be handled in spreadsheets.

### 2.2. Complexity Rating Scale

A 1–5 scale can create a shared vocabulary during discovery sessions. The levels below are reference points; organizations should calibrate them to their industry and scale.

| Score | Description | Indicative Signs |
|---|---|---|
| 1 – Very Low | Simple rules, few cases, predictable | A few stable rules, minimal exceptions, few roles |
| 2 – Low | Multiple conditions, mostly independent and easy to explain | Some branching logic, few exceptions with clear guidelines |
| 3 – Medium | Multiple rules, states, or roles requiring coordination | Interdependent rules, many cases requiring verification |
| 4 – High | Complex rule interactions, significant exceptions, expert input needed | Contextual, permission-based, and time-dependent conditions; trade-offs |
| 5 – Very High | Hard-to-predict problem, deep expertise, many coupled decisions | Tightly coupled rules, hard-to-cover exceptions, costly wrong decisions |

Do not count rules mechanically. Examine how strongly they interact, how hard they are to explain, and how well novel cases can be handled. A hundred independent, easy-to-look-up rules can be less complex than ten interdependent rules.

## 3. Assessing Rate of Change

Rate of change indicates how frequently and profoundly the business area fluctuates. It reflects the pace of change in the market, customers, strategy, policies, regulations, partners, and operations.

Rate of change is not synonymous with software deployment frequency or repository commit counts. A team can deploy dozens of times a day while business rules barely change. Conversely, a pricing policy changing weekly can create immense pressure even if the system only releases monthly.

### 3.1. Sources of Change

- **Market and competition:** competitors introduce new services, pricing, or service models.
- **Customers:** expectations, behaviors, segments, and needs evolve.
- **Strategy:** the organization opens new sales channels, markets, products, or revenue models.
- **Policies and regulations:** contract terms, taxes, privacy rules, standards, or industry regulations change.
- **Partners and suppliers:** APIs, SLAs, delivery workflows, payment methods, or supply availability change.
- **Internal operations:** the organization changes roles, approval thresholds, workflows, or resource allocation.

When investigating, distinguish small parameter tweaks from changes that alter the meaning or structure of the business. Adjusting a price threshold may be simple; adding an auction model, loyalty program, or time-based pricing mechanism can alter an entire rule set.

### 3.2. Dimensions to Consider

**Frequency:** How many meaningful business changes occurred over the past year? Do changes happen seasonally, quarterly, monthly, or continuously?

**Magnitude:** Does each change affect a single parameter, a group of rules, or an entire workflow and set of responsibilities?

**Predictability:** Do changes follow a known schedule or plan, or do they arrive unexpectedly due to competition, customers, and regulations?

**Response time:** How quickly must the organization adapt its business logic to avoid missing opportunities or breaching commitments?

**Blast radius:** Does a change affect one small team or ripple across multiple subdomains, partners, and channels?

### 3.3. Rate of Change Rating Scale

| Score | Description | Indicative Signs |
|---|---|---|
| 1 – Very Low | Business remains stable over long periods | Rare changes, planned months or years ahead |
| 2 – Low | Scheduled changes with limited scope | A few times per year, mostly minor adjustments |
| 3 – Medium | Periodic changes plus some ad-hoc requests | Typically quarterly or monthly, occasionally affecting multiple rules |
| 4 – High | Frequent changes requiring fast organizational response | Monthly or weekly, visibly driven by market or policy |
| 5 – Very High | Continuous, unpredictable business fluctuation | Changes may occur weekly or daily; rapid experimentation and adjustment needed |

Timeframes are illustrative only. A slow-moving industry may consider quarterly changes fast; an advertising or real-time trading platform may view weekly changes as routine. What matters is comparing against the operating tempo and responsiveness demands of that specific domain.

### 3.4. Data Useful for Assessment

- Change history of policies, price lists, rules, and workflows over the last 6–12 months.
- Number of business change requests, categorized by impact level.
- Lead time from request to new business rule taking effect.
- Number of emergency changes, temporary exceptions, or rollbacks to prior rules.
- Changes from regulators, partners, and the market.
- Expert interviews on anticipated changes over the next 6–12 months.

Not every change is tracked in tickets. Ask experts about decisions occurring over email, meetings, spreadsheets, or manual workarounds. If historical data is incomplete, state the confidence level rather than presenting a falsely precise score.

## 4. Assessing Business Value

Business value reflects a subdomain's contribution to the organization's outcomes and direction. Value can manifest as revenue, profit, customer experience, retention, operational efficiency, risk reduction, or competitive advantage.

A key point in DDD is identifying which capabilities help the organization create distinctive value that competitors struggle to imitate. A capability may be necessary to operate without being why customers choose the enterprise. Conversely, a capability barely visible in the UI can create strategic advantage.

### 4.1. Questions to Determine Value

**Strategic contribution**

- Does the subdomain directly support the enterprise's strategic goals or value proposition?
- Does it create something customers notice and value?
- Can competitors easily offer an equivalent capability?
- If this capability were significantly better, what sustainable advantage could the organization build?

**Customer and market impact**

- How does it affect the customer journey, experience, reliability, or satisfaction?
- Does it influence conversion rate, retention, purchase frequency, or customer lifetime value?
- Do any customer segments or markets depend heavily on this capability?

**Financial and operational impact**

- What revenue, profit margin, or business opportunities does it generate?
- How much cost, time, error rate, or manual effort does it reduce?
- If this capability went down, what losses would the organization suffer?

**Risk and obligations**

- Does it affect safety, compliance, privacy, fraud, or reputation?
- If executed poorly, how large are the financial, legal, and operational consequences?
- Do contractual commitments or customer obligations depend on it?

**Future potential**

- Is this a capability the organization is investing in to create a new business model?
- Is current value low but poised to surge when expanding markets or products?
- What evidence supports that potential versus it merely being an assumption?

### 4.2. Business Value Rating Scale

| Score | Description | Indicative Signs |
|---|---|---|
| 1 – Very Low | Minimal impact on outcomes and no differentiation | Minor effect, easily replaceable, mostly internal utility |
| 2 – Low | Supports operations or basic obligations | Necessary, yet limited contribution to strategic outcomes |
| 3 – Medium | Clear impact on efficiency or experience | Meaningfully improves an operational metric or part of the customer journey |
| 4 – High | Major impact on critical business outcomes | Strongly affects revenue, retention, cost, quality, or risk |
| 5 – Very High | Core differentiating capability or decisive for strategic success | Directly tied to value proposition, competitive advantage, or key growth direction |

When scoring, separate **current contribution** from **future strategic potential** if those two levels differ. A new capability may not yet generate substantial revenue while still being a strategic investment. Explicitly record assumptions, evidence, and who is responsible for confirmation.

Do not equate business value with compliance criticality. A tax subdomain can carry severe consequences if mishandled, yet standard tax calculation is rarely a competitive differentiator. Value, risk, and differentiation are related perspectives that should be recorded separately.

## 5. Comparing the Three Assessment Axes

| Axis | Focus | Evidence to Gather | Decision Question |
|---|---|---|---|
| Complexity | Rules, exceptions, states, dependencies, and business knowledge | Rule tables, processing examples, flow diagrams, expert interviews | How much effort is needed to understand and model accurately? |
| Rate of change | Frequency, magnitude, unpredictability, and response time | Change history, business requests, policy and market shifts | How quickly must this capability adapt? |
| Business value | Strategic, customer, financial, operational, and risk contributions | KPIs, strategy, customer feedback, revenue and cost analysis | Why should the organization invest in or protect this capability? |

The three axes answer three different kinds of decisions:

- Complexity tells you how much domain expertise and modeling depth are required.
- Rate of change tells you how much experimentation, configurability, extensibility, and rapid responsiveness are required.
- Business value tells you the priority level and type of investment meaningful to strategy.

A score is only useful when accompanied by descriptions and evidence. Never sum the three scores into one total and use that total to automatically conclude whether a subdomain is core, supporting, or generic. Two subdomains with the same total score may require completely different strategies.

## 6. Assessment Process in a Domain Discovery Session

### Step 1: Define Subdomain and Boundaries

Write the name, purpose, business problem, stakeholders, inputs, outputs, and out-of-scope items. Describe them in business language. If boundaries are not yet agreed upon, clarify them before assessing.

### Step 2: Identify Experts and Stakeholders

Invite frontline operators, policy owners, decision-makers, consumers of the outcomes, and people who understand strategic goals. Do not interview managers alone, as they may miss day-to-day operational exceptions.

### Step 3: Gather Evidence

Combine scenario-based interviews, job shadowing, transaction records, operational data, policy documents, and change history. For each finding, record its source and date.

### Step 4: Assess Complexity

List key rules, processing branches, exceptions, states, roles, and dependencies. Pick a few normal cases and edge cases to test whether the model explains real decisions.

### Step 5: Assess Rate of Change

Review business change history over a representative period. Distinguish parameter adjustments from policy or structural changes. Ask experts about upcoming changes and how fast the organization must respond.

### Step 6: Assess Business Value

Connect the subdomain to strategic goals, customer journeys, revenue, costs, risks, and differentiating capabilities. Use metrics where available; if unavailable, record observations and assumptions needing verification.

### Step 7: Discuss Scores and Confidence Levels

Have participants score independently before discussing. When scores diverge, ask each person to cite examples and evidence. Preserve disagreements if data is insufficient to conclude.

### Step 8: Determine Next Decisions

Select the appropriate investment path: deep discovery and custom modeling, workflow standardization, improving adaptability, integrating an off-the-shelf product, or continuing data collection. Record the owner and next review date.

## 7. Example: Assessing Subdomains of an E-Commerce Marketplace

Suppose an e-commerce marketplace competes on flexible promotional campaigns and personalized shopping experiences. The team is evaluating four subdomains. The scores below are illustrative for a hypothetical context, not an industry benchmark.

| Subdomain | Complexity | Rate of Change | Business Value | Initial Assessment |
|---|---:|---:|---:|---|
| Pricing and Promotions | 5 | 5 | 5 | Overlapping rules, many conditions by customer and campaign; creates direct differentiation |
| Inventory Synchronization | 4 | 3 | 3 | Many states and data-mismatch scenarios; important operationally but not yet a unique advantage |
| Tax Calculation | 4 | 4 | 2 | Rules by region and effective date can be complex, changing with regulations; standard specialized solutions exist |
| Payroll | 2 | 2 | 1 | Relatively standardized workflow with little direct impact on customer value proposition |

### 7.1. Pricing and Promotions

A campaign might simultaneously apply coupon codes, loyalty tier discounts, volume discounts, seller subsidies, and payment-method conditions. The system must resolve precedence, stackability, budget caps, validity windows, customer segments, and handling when a campaign is canceled.

Complexity is high because rules interact. Rate of change is high because the commercial team constantly experiments with campaigns and reacts to competitors. Value is high because crafting tailored offers is part of the assumed competitive strategy. This subdomain is a **core domain** candidate; the organization should invest domain experts, deep discovery, and custom modeling.

### 7.2. Inventory Synchronization

Inventory can change due to orders, cancellations, returns, stock-count adjustments, and seller updates. States such as available, reserved, in transit, and sync error must be clearly distinguished.

Complexity is fairly high due to multiple data sources and events. Rate of change is moderate in this assumption. The capability is crucial to avoid overselling and keep operations running, yet basic synchronization may not create unique differentiation. This is a **supporting subdomain** candidate. If the enterprise builds instant-fulfillment capabilities far superior to competitors, the value assessment may rise and classification should be revisited.

### 7.3. Tax Calculation

Taxes depend on jurisdiction, product category, transaction type, and effective dates. Rules can be complex and change frequently as regulations update. Still, many enterprises can use specialized tax engines maintained by domain-expert vendors.

This subdomain can have high complexity and a high rate of change without creating proprietary competitive advantage. In this assumption, it is a **generic subdomain** candidate: ensure accuracy, compliance, and solid integration, without building the entire tax engine in-house if a commodity solution meets requirements.

### 7.4. Payroll

Payroll typically follows relatively standard processes and regulations, even though it must still handle allowances, deductions, and labor rules. If this is not a differentiating capability for the marketplace, the organization can use an HR product or payroll service. This is a **generic subdomain** candidate in the example context.

### 7.5. Lessons from the Example

Tax calculation shows that a subdomain can be complex and fast-changing yet remain generic. Inventory synchronization shows that an operationally vital capability is not necessarily core. Pricing and promotions shows that when a business area directly creates competitive advantage, the organization has clear reason to invest in proprietary understanding and modeling.

Conclusions can differ under a different business strategy. For a company competing on two-hour delivery, inventory coordination and fulfillment might become core domains. Classification must derive from each organization's strategy and actual capabilities.

## 8. Using the Three Axes to Guide Investment

There is no single formula suitable for every organization. The combinations below can serve as discussion prompts:

| Complexity | Rate of Change | Business Value | Direction to Consider |
|---|---|---|---|
| High | High | High | Invest experts, continuous discovery, clear domain model, and rapid adaptability |
| High | Low | High | Invest in deep understanding, rule control, and correctness; changes may need strict approval |
| Low | High | High | Prioritize experimentation, configurability, and fast change deployment; avoid rigid architecture |
| High | High | Low | Consider simplification, standardization, specialized products, or offloading to a vendor |
| Low | Low | Low | Keep the solution simple, automate just enough, or use shared capabilities |
| Medium | Medium | Medium | Balance cost, control, and extensibility; reassess when strategy changes |

You can visualize how the results are applied:

~~~mermaid
flowchart TD
    A["Define subdomain"] --> B["Gather business evidence"]
    B --> C["Assess complexity"]
    B --> D["Assess rate of change"]
    B --> E["Assess business value"]
    C --> F["Discuss assessment profile"]
    D --> F
    E --> F
    F --> G{"Creates strategic differentiation?"}
    G -->|Yes| H["Consider Core Domain"]
    G -->|No| I{"Custom supporting capability?"}
    I -->|Yes| J["Consider Supporting Subdomain"]
    I -->|No, common problem| K["Consider Generic Subdomain"]
    H --> L["Choose investment level and development approach"]
    J --> L
    K --> L
    L --> M["Monitor changes and re-evaluate"]
~~~

Complexity and rate of change primarily help determine design style, expert involvement, and required flexibility. Strategic value and differentiation guide Core, Supporting, and Generic classification. Never let a score threshold automatically dictate classification.

## 9. From Assessment to Core, Supporting, and Generic Classification

In DDD strategic design, the three subdomain types are used to pinpoint where the organization must concentrate capability.

### Core Subdomain

A core subdomain holds business capabilities that create competitive differentiation or fulfill a key value proposition of the organization. This is where the organization usually needs deep understanding, strong experts, and continuous improvement.

Common characteristics:

- Tied directly to strategy and why customers choose the enterprise.
- Has rules or decisions reflecting proprietary organizational knowledge.
- May need to change in response to competition and business model experiments.
- Worth investing in domain modeling, ubiquitous language, design, and thorough testing.

Core does not mean the software must be the most technically complex or have the most code. A simple algorithm producing a unique experience can still belong to core. Conversely, an extremely complex problem standardized across an industry might not be core.

### Supporting Subdomain

A supporting subdomain provides capabilities required for core to operate, though it is not itself a primary source of differentiation. It may carry organizational specifics that generic products cannot fully satisfy, yet strategic investment is usually lower than for core.

Common characteristics:

- Essential for overall workflows or services.
- Can contain custom rules, yet is not the main competitive advantage.
- Can use fit-for-purpose builds, simplified processes, or shared components.
- Avoid over-investing in models and architecture if the return does not justify it.

### Generic Subdomain

A generic subdomain solves common problems faced by many organizations, where products, services, or standard solutions usually already exist on the market.

Common characteristics:

- Not the capability that makes customers pick the enterprise specifically.
- Rules are often standardized by industry, law, or convention.
- Can be bought, subscribed to, library-based, or integrated via specialized services.
- Focus needed on vendor selection, configuration, integration, security, and data control.

Generic does not mean unimportant. Payroll, taxes, identity verification, or payments can heavily affect operations and risk. A generic classification only states that the organization generally does not need to build competitive advantage by reinventing that whole problem.

### 9.1. Do Not Infer Classification from Scores Alone

| Observation | Conclusion to Avoid | Right Way to Evaluate |
|---|---|---|
| Very high complexity | Definitely Core | Determine whether complexity stems from proprietary knowledge or a common problem |
| Changes very frequently | Definitely Core | Check whether changes come from competitive strategy or solely external regulations |
| High operational value | Definitely Core | Distinguish essential operational capabilities from differentiating capabilities |
| Product can be bought | Definitely Generic | Check whether the product truly satisfies the organization's policies, experience, and constraints |
| Currently low complexity | No need to care | Examine strategic role and future change potential |

Classification is a strategic decision that domain experts, product owners, and architects must discuss together. When strategy, markets, or organizational capabilities change, classifications can change too.

## 10. Relationship to Bounded Contexts and Architecture

Subdomains describe how business problems are divided. Bounded Contexts define boundaries within which a model and ubiquitous language hold consistent meaning. The two concepts are related but not identical and do not require a one-to-one mapping.

The three-axis assessment can provide design clues:

- A subdomain with many distinct policies, terms, and decisions may need a bounded context with an explicit model.
- A fast-changing subdomain may need boundaries that limit the ripple effect of changes onto other models.
- A core subdomain may need a team owning domain knowledge and evolving a deep model.
- A generic subdomain may be integrated across a clear boundary to shield internal models from an external product's representation.
- A supporting subdomain can be organized as a simple model, provided its boundaries and responsibilities are clearly understood.

Do not automatically create one bounded context per subdomain or one microservice per bounded context. Boundaries must reflect language, models, ownership, and change dynamics. Deployment architecture is a subsequent decision that also depends on operational requirements, data, and team capabilities.

## 11. Assessment Documentation Template

Each subdomain should have a profile concise enough for discussion and clear enough for others to verify:

| Field | Content |
|---|---|
| Subdomain name | Agreed business name |
| Purpose | Business problem or capability addressed |
| Boundary | In-scope, out-of-scope, and stakeholders |
| Complexity | Score 1–5, signals, examples, and evidence |
| Rate of change | Score 1–5, observation period, and sources of change |
| Business value | Score 1–5, strategic outcomes, and relevant metrics |
| Confidence level | High, medium, or low; note missing data |
| Proposed classification | Core, Supporting, Generic, or pending verification |
| Investment decision | Build, buy, integrate, simplify, or continue discovery |
| Validator | Business expert and accountable owner |
| Review date | Date or event triggering re-assessment |

Example record:

~~~text
Subdomain: Pricing and Promotions
Purpose: Determine final selling price and eligible offers for each order.
Boundary: Includes campaign rules, eligibility conditions, and offer precedence;
excludes payment processing.

Complexity: 5/5
Evidence: Many rules can stack or exclude one another;
must evaluate customer segment, timing, and campaign budget.

Rate of change: 5/5
Evidence: Commercial team launches and adjusts campaigns continuously;
competition drives rapid response demands.

Business value: 5/5
Evidence: Personalized promotions are part of the customer acquisition
and retention strategy.

Proposed classification: Core Subdomain
Investment decision: Retain domain experts, continuous discovery, and custom
modeling; monitor impact of changes on related contexts.
Confidence level: Medium; needs further validation with retention and margin data.
Validator: Pricing and promotions business owner.
Review when: Pricing strategy or revenue model changes.
~~~

## 12. Common Mistakes

**Assessing by gut feel without evidence.** An experienced person may judge accurately, yet examples, records, and data are needed so the whole team understands why. Mark which findings are verified and which remain assumptions.

**Equating business complexity with technical complexity.** A system with many tables, integrations, or legacy code does not prove the subdomain is complex in business terms. Analyze rules and decisions first.

**Counting software changes instead of business changes.** Release frequency does not reflect how often policies, needs, or business rules change. Use business change history.

**Treating operational importance as competitive advantage.** A capability can be critical because failure causes damage while still being a standard problem you can buy. Distinguish essentiality, risk, and differentiation.

**Summing scores into a single number.** A total score hides the distinct nature of the three axes. Keep the three-dimensional profile and use it to discuss investment decisions.

**Scoring before subdomain boundaries are clear.** Unaligned scope makes scores incomparable. Define purpose, inputs, outputs, and responsibilities first.

**Using one scale across industries without calibration.** Normal pace of change and complexity differ across banking, e-commerce, and manufacturing. Rating scales need appropriate baselines.

**Treating classification as permanent.** A supporting subdomain can become core when strategy changes; a core subdomain can become commodity when the market standardizes. Re-evaluate on appropriate events and cadences.

**Buying a generic solution without checking boundaries.** Commodity products can still impose unsuitable data models or terminology. Define integration, language translation, and protection for internal models.

## 13. How to Run a Short Assessment Workshop

For a subdomain with a relatively clear scope, you can run a working session in this sequence:

1. The business owner describes the subdomain's purpose and key outcomes.
2. A frontline operator walks through one normal case and one exception case.
3. The group lists key rules, dependencies, states, and points requiring expert judgment.
4. Everyone reviews business change history and drivers of change.
5. Connect the capability to strategy, customer journeys, revenue, costs, and risks.
6. Each participant scores the three axes independently, then explains differences with evidence.
7. Propose a classification and investment decision; note remaining uncertainties.

Useful questions:

- "If a new person joins this business area, which rules and exceptions must they learn before handling cases independently?"
- "Which cases usually cause teams to disagree or escalate to an expert?"
- "Over the past year, what change forced the organization to adjust how it operates?"
- "If a competitor executes this capability better, will customers notice and switch?"
- "If we do not build this capability ourselves, is there a product or service that meets our requirements?"
- "What could make today's assessment invalid six months from now?"

## 14. Self-Check Criteria

Before using assessment results for strategic or architectural decisions, check:

- Have stakeholders agreed on the subdomain's boundaries and purpose?
- Is the complexity score grounded in business rules, exceptions, states, and dependencies?
- Has business complexity been distinguished from technical complexity?
- Was rate of change assessed using business change history and change drivers?
- Were frequency, magnitude, and predictability of changes all considered?
- Is business value tied to strategy, customers, financial outcomes, or risk?
- Were essential capabilities distinguished from capabilities creating competitive differentiation?
- Does each score have examples, sources, and a confidence level?
- Is the Core, Supporting, or Generic classification explained by strategic context?
- Does the investment decision align with all three axes?
- Have a timeframe or trigger events for re-assessment been defined?

Assessment results are not a static label pasted onto a subdomain. They are an evidence-based expression of problem difficulty, pace of change, and capability contribution. When these three dimensions are understood separately, the organization can concentrate experts and modeling effort where advantage is created while keeping supporting and generic capabilities at an appropriate investment level.
