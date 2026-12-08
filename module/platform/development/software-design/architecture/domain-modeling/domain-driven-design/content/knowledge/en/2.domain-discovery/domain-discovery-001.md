# Identifying Business Goals, Problem Scope, and Stakeholders

In Domain-Driven Design (DDD), domain discovery begins with understanding what the business is trying to achieve, what problem is blocking that outcome, and who holds the relevant knowledge or decision-making authority. This is the step of exploring the **problem space** before designing the **solution space**.

A development team can build software that matches every requirement written in a ticket and still solve the wrong problem. For example, a request to "add an inventory confirmation button" describes a proposed solution; it does not explain why inventory needs to be confirmed, who is experiencing difficulty, what the current loss is, or which business outcome needs to change. DDD requires the team to work with domain experts to clarify those questions before deciding on the software model.

## 1. Why Discover Goals and Scope First?

DDD treats software as a model serving a specific business domain. The quality of the model depends heavily on how well the team understands that domain. If the team starts from screens, database tables, or technical requirements, it is easy to bake their own assumptions into the design and miss the business's actual rules.

Domain discovery helps the team:

- **Choose the right problem:** distinguish symptoms, root causes, and proposed solutions.
- **Create a shared understanding:** domain experts, users, managers, and engineers can use common terminology and describe the same desired outcome.
- **Set sensible boundaries:** determine which part of the business needs to be studied in this iteration, what dependencies exist, and what is out of scope.
- **Prioritize value:** focus on problems that significantly impact business goals rather than trying to automate every process.
- **Prepare for strategic design:** establish the basis for identifying domains, subdomains, bounded contexts, and relationships between contexts in subsequent steps.

Discovery is not meant to produce a complete specification of every feature. The goal is to gain sufficient understanding so the team can make well-founded design decisions and clearly know what still needs verification.

## 2. Distinguishing Business Domain, Goal, and Problem

These three concepts are closely related, yet they answer different questions.

| Concept | Question to Answer | Example |
|---|---|---|
| **Domain** | What area of business is the enterprise operating in? | Online retail, online education, insurance management |
| **Business goal** | What outcome does the enterprise want to achieve, and why is it important? | Reduce orders canceled due to inaccurate inventory information |
| **Problem** | What is happening that prevents the goal from being achieved? | Multiple sales channels use stale inventory counts, so they may accept orders exceeding actual stock |
| **Proposed solution** | What approach is one party considering? | Synchronize inventory more frequently or add a stock reservation step |

The domain is the broad context of business activity. The goal describes the state the enterprise wants to reach. The problem explains the gap between the current state and the desired state. A solution is a hypothesis about how to close that gap; it should be evaluated after the problem is clear.

### 2.1. Writing Goals in Terms of Outcomes

A good goal describes an outcome that is meaningful to the business or customers. "Build a new inventory service" is an implementation goal. "Reduce the number of confirmed orders that cannot be fulfilled" describes a business outcome.

When clarifying a goal, ask:

1. Who benefits if the goal is achieved?
2. What value is created or what loss is reduced?
3. Why is this goal important right now?
4. What data can be used to observe or measure the outcome?
5. Who has the authority to confirm that the outcome has been achieved?

Goals can cover many types of value: increasing revenue, reducing cost, reducing risk, regulatory compliance, improving experience, increasing operational capability, or shortening processing time. Do not assume every project must optimize revenue.

### 2.2. Turning Solution Requests into Problem Questions

When receiving a request that is already tied to a solution, pause technology selection and ask backward about the real-world situation.

| Stated Request | Discovery Questions |
|---|---|
| "Need to add an order approval screen" | What decision is missing? Who needs to make the decision? What happens if it is not approved? |
| "Need real-time data synchronization" | Which data needs to be fresh, how fresh does it need to be, and which business decision depends on that freshness? |
| "Need a summary report" | Who uses the report, what do they need to decide, and how does current information fall short? |
| "Need to automate the process" | Which step is labor-intensive or error-prone? Which rules can be automated, and which cases still require human handling? |

Not every proposed solution is wrong. It simply is not yet evidence that the team understands the problem. After clarifying the context and success criteria, the team can confirm, adjust, or discard that solution.

## 3. Identifying and Describing the Problem

A business problem should be described using observable events, impact, and the context in which it occurs. Avoid vague conclusions such as "the system is slow," "the process is inefficient," or "hard for users to use" without concrete examples.

You can use the following structure to draft an initial description:

> When **[subject/situation]**, **[what is happening]**, causing **[affected party]** to suffer **[business impact]**. This makes **[goal]** hard to achieve. Currently the team knows **[evidence]** and still needs to verify **[assumptions/questions]**.

Example:

> When multiple sales channels receive orders nearly simultaneously, each channel may rely on an inventory count that has not yet been updated. Operations staff have to contact customers to cancel or modify orders, increasing handling cost and reducing service reliability. The business wants to reduce the number of confirmed orders that cannot be delivered. The team needs to check inventory update timing, stock reservation rules, and how conflicts are handled when two orders compete for the same stock.

### 3.1. Separating Symptoms, Causes, and Consequences

- **Symptoms** are observable signs: orders are canceled, staff have to re-enter data, customers call support repeatedly.
- **Possible causes** are the conditions or rules that produce the symptoms: delayed inventory data, missing reservation rules, channels calculating available stock differently.
- **Consequences** are the effects on customers or the business: lost revenue, higher operational costs, reduced trust, or increased risk.

Do not treat an initial hypothesis as a proven cause. Look for scenarios, data, and people who can confirm or refute each hypothesis. One symptom can have multiple causes; one cause can also produce multiple symptoms.

### 3.2. Understanding Actual Processes and Rules

Ask participants to describe a specific recent case from the moment it started until it was resolved. For each step, explore:

- Who initiates or performs that step?
- What information do they need to act?
- What rules or conditions do they rely on to decide?
- How does a normal case unfold? What about exceptional cases?
- Which systems, departments, or partners are involved?
- Where is data created, modified, confirmed, or handed over?
- When there is a discrepancy, who detects it and who has the authority to handle it?

These questions help uncover the behavior and rules of the business domain, rather than merely recording screen names or steps in the current UI.

## 4. Setting Problem Scope Boundaries

Scope indicates which part of business operations the team is studying, at what level of detail, and under what conditions. If the scope is too broad, the team struggles to agree on goals and define an endpoint. If the scope is too narrow, the team may miss causes or dependencies outside a single process.

### 4.1. Defining Start and End Points

Describe the business flow using a starting event or condition and an ending outcome or condition. Then clarify the important exceptional situations.

Example for the inventory problem:

- **Start:** a customer submits a request to order an item.
- **Expected end:** the system confirms the order with the fulfillable quantity, or rejects/proposes an alternative according to agreed rules.
- **Exceptions to consider:** multiple simultaneous requests, damaged goods, order cancellation while stock is reserved, un-updated warehouse data, or an unresponsive warehouse.

Start and end points help the team identify the interactions that need to be understood. They do not presume that the entire flow must belong to a single service or a single bounded context.

### 4.2. Explicitly Stating In-Scope and Out-of-Scope

A simple scope table helps stakeholders spot disagreements early.

| In Scope | Out of Scope in This Discovery Iteration |
|---|---|
| How sellable stock quantity is determined | Supplier selection and contracting process |
| Stock reservation rules when receiving an order | Delivery route optimization |
| Handling two requests competing for the last unit of stock | Marketing and promotion policies |
| Releasing stock when an order is canceled | Accounting and payment reconciliation |

This is only an example of how to record scope. In a real project, if an out-of-scope area directly affects the goal or contains critical rules, the team must record it as a dependency or open question. "Out of scope" does not mean "unrelated."

### 4.3. Identifying Perspectives and Constraints

Scope must state constraints that could alter discovery outcomes, such as:

- Sales channels, product types, regions, or customer segments under consideration.
- Current process only or future process as well.
- Time period and accessible data sources.
- Legal regulations, contracts, internal policies, or audit requirements.
- Legacy systems, partners, and operations teams involved.
- Limited time, budget, staffing, or access permissions.

Document assumptions and dependencies explicitly. For example: "The team assumes warehouse inventory figures are the primary operational data source; needs confirmation from the warehouse manager." A documented assumption can be tested; an unspoken assumption often turns into a design defect.

## 5. Identifying and Analyzing Stakeholders

A **stakeholder** is an individual, group, or organization that has an interest, responsibility, influence, or is affected by the problem and project outcomes. Stakeholders are not just the direct users of the software.

In DDD, it is essential to find people who understand the business rules and can explain why processes work the way they do today. These people are often **domain experts**. A domain expert may be a veteran operations staff member, a business specialist, a process manager, or someone accountable for a specialized decision. Senior job titles do not automatically equate to deep knowledge of all rules; people who handle exceptions directly sometimes hold knowledge that formal documentation fails to capture.

### 5.1. Common Stakeholder Groups

| Group | Interests or Contributions | What to Verify |
|---|---|---|
| Sponsors, business leadership | Goals, value, budget, and priority level | Who is ultimately accountable for the outcome? |
| Product or process owners | Scope, priorities, business decisions | Who has authority to finalize scope and resolve priority conflicts? |
| Domain experts | Terminology, rules, exceptions, and business history | Who has hands-on experience with difficult cases? |
| Direct users | Daily work, pain points, and current workarounds | Which roles have different workflows? |
| Operations and support | Operability, incident handling, and handovers | Who takes over when the process fails? |
| Finance, legal, safety, or compliance | Risks, controls, obligations, and evidence | Are there mandatory regulations or limits? |
| Engineering and architecture team | Related systems, data, integrations, and technical constraints | Which technical dependencies affect scope? |
| Partners or suppliers | Service commitments, data, and exchange workflows | Which external dependencies could disrupt the flow? |
| Customers or beneficiaries | Needs, expectations, and impact of the problem | Does the team have direct evidence from beneficiaries yet? |

Not every project needs all the groups above. Select stakeholders based on scope and the decisions that need to be made. Also distinguish people who **have knowledge**, people who **are impacted**, people who **have decision authority**, and people who **perform the work**; one person may hold multiple roles, but these roles are not identical.

### 5.2. Stakeholder Mapping

For each stakeholder or stakeholder group, record at a minimum:

| Information | Meaning |
|---|---|
| Role and responsibilities | Which part of the business are they involved in? |
| Goals and concerns | What do they want to protect or improve? |
| Domain knowledge | Which rules, common cases, and exceptions do they understand? |
| Decision authority | Can they decide, approve, or only advise? |
| Influence and impact level | How does the outcome change their work or interests? |
| Engagement approach | Is an interview, observation, workshop, or outcome sign-off needed? |
| Conflicts or dependencies | Do their goals differ from those of other groups? |

Do not rely solely on a power/interest matrix to select participants. That approach is useful for communication planning, but it can overlook frontline staff with deep knowledge of exceptions or heavily impacted customers with little organizational power.

### 5.3. Handling Conflicting Perspectives and Goals

Departments may define "success" differently. Sales wants fast order confirmation; the warehouse wants enough time to inspect goods; customer care wants consistent information; finance wants to minimize refunded transactions.

When disagreements arise:

1. Record each party's viewpoint in their own language.
2. Ask about real-world situations and consequences that lead them to prioritize that way.
3. Distinguish mandatory rules, negotiable policies, and personal preferences.
4. Find the person with authority to resolve conflicts or an appropriate decision-making process.
5. Record the decision, rationale, confirming party, and remaining open issues.

Do not force parties to agree by picking one shared term when they are talking about two different concepts. The difference may reflect two processes, two policies, or two business perspectives that genuinely need to be modeled.

## 6. Gathering Insights from Reality

No single discovery technique fits every domain. Combine stakeholder conversations, job observation, data review, and process modeling to cross-check information.

### 6.1. Scenario-Based Interviews

Interviews should start from a specific case rather than overly broad questions like "What is your process?". For example:

- "How did the most recent undeliverable order happen?"
- "Who detected the issue first? What information did they rely on?"
- "What was the next decision? Which rules governed that decision?"
- "How did this case differ from a normal case?"
- "If it isn't handled properly, how are customers or the business affected?"
- "Are there times when the actual process differs from documentation or policy?"

Ask follow-up questions to clarify terms like "confirmed," "in stock," "valid order," or "completed." Familiar words can carry different meanings across departments.

### 6.2. Work Observation

Observing people doing their work in a real setting helps uncover manual steps, private spreadsheets, out-of-band communication, and exception handling. Ask permission appropriately, respect sensitive data, and document the process rather than evaluating individuals. A documented process may differ from how staff actually get the job done under time pressure.

### 6.3. Workshops and Event Storming

Workshops help multiple roles build a shared picture of the process together. A useful technique in DDD is **Event Storming**: the group lists domain events that have occurred, arranges them along a timeline, and then adds commands, actors, policies, and questions to clarify where appropriate.

Example of a simple event sequence in order processing:

```mermaid
flowchart LR
    A[Order Requested] --> B[Inventory Checked]
    B --> C{Sufficient Stock?}
    C -->|Yes| D[Stock Reserved]
    D --> E[Order Confirmed]
    C -->|No| F[Request Rejected or Alternative Proposed]
```

The diagram above only illustrates a simple flow. During real discovery, the team needs to uncover events, conditions, and exception branches from people who understand the business. Event Storming supports exploring language and behavior; it does not automatically determine architecture, services, or bounded contexts.

### 6.4. Verifying with Data and Documentation

Cross-check verbal accounts against operational data, incident reports, contracts, policies, forms, and process documentation when access is permitted. Data can show frequency or impact; interviews help explain why events occur. Both have limits: data may be incomplete or skewed, while participants' memories may be incomplete.

Record the source of each statement: who provided it, where it was observed, what time period the data covers, and the level of certainty. Clearly distinguish **confirmed**, **assumed**, and **unknown**.

## 7. Defining Success Criteria

Goals are only useful when stakeholders can recognize progress and confirm outcomes. Choose metrics that reflect business value, have an agreed definition, and have available data sources.

For the inventory example, metrics could include:

- Rate of confirmed orders that later cannot be delivered due to stockouts.
- Number of times staff must contact customers to change or cancel orders due to inventory discrepancies.
- Time from receiving an order request to making a fulfillment decision.
- Discrepancy rate between stock considered available by the system and actual sellable stock.

Before setting quantitative targets, agree on calculation methods, data scope, measurement windows, and baseline values. An illustrative target could be "reduce the rate of orders canceled due to stockouts across in-scope sales channels"; exact numbers and deadlines must be confirmed by the business based on real data and priorities.

Avoid choosing metrics that are easy to measure but do not represent outcomes. For example, number of screens deployed or tickets closed are project output metrics, not proof that the business problem has been solved.

## 8. Recommended Discovery Workflow

Discovery activities can be organized into the following steps. This is an iterative loop you can revisit when new evidence emerges, not a rigid waterfall required to finish in one pass.

1. **Prepare:** read the initial request, identify the sponsor, discovery session purpose, and known constraints.
2. **Clarify goals:** ask about desired outcomes, value, priority, and how success will be confirmed.
3. **Describe the problem:** gather specific scenarios, symptoms, impacts, and hypotheses about causes.
4. **Identify stakeholders:** find impacted people, executors, domain experts, decision-makers, and dependent parties.
5. **Explore processes:** interview, observe, run workshops, and cross-check data to understand behavior, rules, and exceptions.
6. **Set boundaries:** define start points, end points, in-scope/out-of-scope items, constraints, and dependencies.
7. **Agree on criteria:** finalize metrics, calculation methods, data sources, and who signs off on outcomes.
8. **Confirm understanding:** play back the problem description, terminology, scope, and open questions to stakeholders for feedback.

If along the way the team discovers the initial goal is no longer accurate or the scope fails to explain the main cause, update the discovery artifacts and re-confirm with the appropriate authority.

## 9. Integrated Example: Reducing Unfulfillable Orders

Suppose a retail company operates a website, a mobile app, and an agent-assisted sales channel. Customers occasionally place orders for products that the warehouse no longer has enough stock to fulfill. Departments describe the problem differently: sales says orders need faster confirmation, the warehouse says figures update slowly, and customer care says they receive information too late.

### 9.1. Initial Discovery Results

| Item | Agreed or To-Be-Verified Content |
|---|---|
| Domain | Omnichannel retail |
| Business goal | Reduce confirmed orders that cannot be delivered due to stockouts; improve reliability of customer commitments |
| Observed problem | Multiple channels may use inconsistent inventory information when accepting orders |
| Impact | Increased order cancellations/modifications, increased support workload, and reduced customer trust |
| Initial scope | From receiving an order request to determining fulfillment capability and reserving stock or rejecting the request |
| Initially out of scope | Purchasing from suppliers, delivery optimization, and payment reconciliation |
| Stakeholders to involve | Sales manager, warehouse manager, order processors, customer care, process owner, engineering team, and customer representatives |
| Hypotheses to test | Update latency, reservation rules, and concurrent request handling may contribute to the problem |
| Tracking criteria | Rate of undeliverable orders due to stockouts, number of manual interventions, and time to make a fulfillment decision |

### 9.2. Questions to Answer Before Design

- Is "available inventory" defined identically across all channels? How are reserved stock, damaged stock, or stock awaiting inspection counted?
- When two orders simultaneously request the last unit of stock, what is the priority rule?
- At what moment is an order considered confirmed? Under what conditions can a reservation be canceled?
- Who has the authority to resolve discrepancies between system figures and actual warehouse stock?
- How does each channel exchange data with the warehouse system? Are there partner constraints or commitments?
- When do customers need to be notified, and who is responsible for the notification content?

These questions show that the team is still investigating business rules and boundaries. Only after obtaining answers and evidence can the team evaluate how to divide responsibilities across parts of the domain, identify subdomains, and explore suitable bounded contexts.

## 10. Expected Discovery Outputs

A concise yet verifiable discovery package typically includes:

| Output | Content to Record |
|---|---|
| Business goal | Desired outcome, rationale, and accountable sign-off owner |
| Problem description | Scenario, symptoms, impact, evidence, and hypotheses |
| Scope | Start/end points, inclusions, exclusions, and dependencies |
| Stakeholder map | Roles, concerns, knowledge, decision authority, and engagement mode |
| Initial glossary | Key domain terms with confirmed definitions |
| Success criteria | Metrics, calculation formulas, baseline, data sources, and confirming owner |
| Assumptions and open questions | Unproven statements, person needed for verification, and next steps |

Before moving into deeper modeling, check:

- Can stakeholders articulate the goal with a compatible understanding?
- Is the problem described using concrete scenarios and evidence?
- Does the scope have clear boundaries and documented key dependencies?
- Have domain experts been identified for primary rules and exceptions?
- Are decision-makers and outcome sign-off owners clearly identified?
- Are success criteria measurable or verifiable?
- Are assumptions, contradictions, and unresolved questions documented?

If any answer is missing, the team can continue focused discovery. There is no need to pretend everything is clear; what matters is knowing precisely which parts are confirmed and which remain hypotheses.

## 11. Common Mistakes

**Starting from requested technology or features.** The team may implement the exact proposed solution without improving business outcomes. Trace back from the request to the scenario, impact, and goal.

**Leaving scope too broad.** Phrases like "digitize all operations" do not help the team know what to explore first. Constrain by outcome, process, subject, and start/end points.

**Interviewing only managers.** Managers may understand goals and policies, while frontline staff handling exceptions know how work actually happens. Cross-check multiple viewpoints.

**Treating current documentation as complete truth.** Documentation can be outdated, miss exceptions, or describe an idealized process rather than the active one. Verify through observation and real examples.

**Confusing stakeholders with software users.** Customers, partners, regulators, operations teams, and risk owners can all be stakeholders even if they never log into the system.

**Failing to record conflicts.** Two departments may use the same word with different meanings or hold different priority policies. Preserve the differences to verify and make transparent decisions.

**Setting metrics disconnected from value.** Completing features or increasing automated actions does not prove the problem is solved. Measure outcomes that the business and customers care about.

**Locking in technical boundaries too early.** A current process, department, or system does not necessarily correspond to a bounded context. Model boundaries must reflect consistent language and business rules; that requires further discovery and verification.

## 12. Self-Check Questions

1. Why is "build an inventory service" not yet a business goal description?
2. How do you distinguish symptoms from root causes of a business problem?
3. Why must scope explicitly state both out-of-scope items and dependencies?
4. Must a domain expert necessarily be the most senior manager? Explain.
5. When sales and warehouse have different definitions of "available stock," how should the team handle it?
6. Why is the number of completed features insufficient to prove a project creates value?
7. What does Event Storming help discover, and why do its results not automatically determine bounded contexts?

## Conclusion

Domain discovery in DDD begins by understanding the outcome the business needs to achieve, the real-world problem blocking that outcome, the boundaries to study, and the people who hold knowledge or decision authority. Goals, problem descriptions, scope, stakeholders, success criteria, and open questions form a shared foundation for the team. Once this foundation is clear and verified, identifying subdomains, bounded contexts, context maps, and building tactical models will rest on much firmer business ground.
