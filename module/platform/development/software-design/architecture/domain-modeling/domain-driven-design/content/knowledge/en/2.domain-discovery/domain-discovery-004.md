# Distinguishing Current Activity from Policies and Desired Outcomes

In Domain-Driven Design (DDD), domain discovery begins with understanding how the organization currently operates, how people make decisions, and what outcomes they want to achieve. These three aspects are related, yet not synonymous:

- **Current activity** describes what is actually happening in day-to-day work.
- **Policy** describes principles or criteria governing how decisions are made.
- **Desired outcome** describes the result to be achieved in the future.

Mixing the three makes it easy for developers to turn a temporary habit into a business rule, mistake an unenforced regulation for actual behavior, or build software to automate the current workflow even when that workflow is flawed. Separating them helps developers and domain experts agree on the problem to solve before discussing solutions.

## 1. Three Perspectives to Keep Separate

### Current Activity: What Is Actually Happening?

Current activity (as-is) is an evidence-based description of how work is performed at the time of investigation. It includes participants, triggering events, work sequence, information used, handoffs, outcomes, exceptions, and incident handling.

When exploring current activity, record both the formal workflow and how staff actually get the job done. A documented process might state that requests are processed automatically, while staff still have to download spreadsheets, make verification calls, and re-enter data. Those manual steps are part of the reality that needs to be discovered.

Current activity answers these questions:

- Who performs the work and who is accountable for the outcome?
- What causes the work to start?
- Where do practitioners get information and what outputs do they produce?
- In what sequence do steps occur? Do any steps run in parallel?
- Between which roles or departments is work handed off?
- How do normal cases and exception cases differ?
- Are manual operations, spreadsheets, messages, or shadow systems being used?
- How many cases fail, bounce back, or require rework?

A good description of the current state can be verified with a concrete case, workplace observation, transaction records, system logs, or operational metrics. Statements like "the department always checks on the same day" remain hypotheses until data or examples confirm them.

### Policy: How Are Decisions Guided?

A policy is a principle, criterion, or guideline an organization uses to decide what to do in a situation. Policies may be written in regulations, contracts, internal guidelines, or exist only as word-of-mouth experience.

Policies typically surface at decision points: accept or reject, which case to prioritize, who has approval authority, which price tier applies, or when escalation is needed. A policy can be expressed at a directional level, then concretized into testable business rules.

Example:

- Direction: prioritize customers experiencing longer service interruptions.
- Concrete rule: requests with interruption duration over four hours are placed in the high-priority group.
- Decision authority: shift leads may approve reimbursements below a specified threshold.

During investigation, distinguish **published policy**, **actively enforced policy**, and **how staff actually decide**. These three may not align. Staff might not know a new regulation, the system might not support it yet, or managers might grant exceptions. Do not conclude a policy is in effect simply because it appears in documentation; nor conclude a repeated behavior is a policy without verifying its basis and authority.

Policy answers these questions:

- What criteria are used to make decisions?
- To which subjects and situations does this rule apply?
- Who holds authority to decide or grant exceptions?
- When multiple criteria conflict, which criterion takes priority?
- Does the policy stem from law, contracts, customer commitments, or business choice?
- Since when has the policy been effective, who manages it, and how is it reviewed?
- Are there examples showing the policy is applied differently across teams or channels?

### Desired Outcome: What Result Does the Organization Want?

A desired outcome (to-be outcome) describes the state or result stakeholders want to achieve. Goals explain why change is needed. They may relate to customers, revenue, cost, quality, speed, risk, compliance, or staff experience.

Goals should be phrased in terms of observable or measurable outcomes. "Build a self-service screen" is a solution idea. "Customers can submit return requests without calling support, and receive a decision within one business day" describes the desired outcome much more clearly.

A useful goal typically states:

- **Beneficiary:** customers, staff, partners, or the organization.
- **Outcome to improve:** processing time, error rate, cost, satisfaction level, or another metric.
- **Current level and target level:** having baseline figures to know the gap to close.
- **Scope and deadline:** business unit, channel, transaction type, and target timeframe.
- **Constraints or limits:** quality, safety, compliance, budget, and risk that cannot be traded off.

Not every goal can be quantified right from the start. When data is lacking, document assumptions explicitly and determine how to collect baseline metrics. Avoid inventing numbers just to make a goal look concrete.

## 2. Comparing the Three Perspectives

| Perspective | Focus | Key Question | Common Evidence |
|---|---|---|---|
| Current activity | Ongoing behavior and workflows | What actually happens? | Observation, records, logs, scenario-based interviews |
| Policy | Decision principles and criteria | Why was that decision made? | Regulations, contracts, decision tables, approval/rejection examples |
| Desired outcome | Future result to achieve | What will success look like? | Target metrics, stakeholder needs, commitments, acceptance criteria |

You can remember this via three questions: **what is being done**, **on what basis are decisions made**, and **what do we want to achieve**. A single statement can contain all three; when it does, split it into smaller statements so each can be verified separately.

## 3. Example: Discovering the Order Return Process

Suppose an online store wants to improve receiving and handling return requests. During a discussion, stakeholders say:

> Customers call support within seven days, staff check the order and send a request to the warehouse. We want same-day automated completion.

This statement looks simple yet contains multiple types of information. Let us separate and verify each part.

### 3.1. Recording Current Activity

Observing several recent requests shows:

1. Customer calls support or submits a form on the website.
2. Support staff look up the order by order ID.
3. Support staff check the return reason and note the product condition described by the customer.
4. If order status is unclear, staff message the warehouse to verify.
5. Support staff enter the result into a shared tracking spreadsheet.
6. Warehouse receives the goods, inspects the product, and sends back the result.
7. Support staff notify the customer of the outcome and forward the refund request to the relevant department.

This is a current-state description, not a conclusion that every step is necessary. Continue examining other cases: customer received the wrong item, item damaged during delivery, partially paid order, customer lacks order ID, or warehouse cannot yet confirm item condition.

### 3.2. Finding Policies Behind Decisions

In the flow above, several decision points appear:

- Is the request eligible for return?
- How is a damaged product handled differently from a customer changing their mind?
- Who has authority to accept a request when information is incomplete?
- When must it wait for warehouse inspection?
- Who has authority to approve exceptions?

Through discussions and document review, the team may discover active rules such as:

- Standard requests are accepted within seven days of customer receipt.
- Used products are ineligible under standard return policy.
- Incorrectly delivered or damaged items must be reviewed under the delivery error handling policy.
- Support staff may directly approve cases meeting all conditions; exceptions must be escalated to a manager.

These rules must be confirmed with an authorized person and appropriate evidence. If documentation states a seven-day window while staff apply ten days, record the difference and investigate why. Do not quietly pick one number as "truth."

### 3.3. Expressing Goals as Outcomes

"Same-day automated completion" is not clear enough. Does completion here mean request intake, eligibility decision, receiving goods, inspection, or refunding? Which return types are processed automatically? Which metrics ensure speed does not compromise fraud control?

A clearer goal might be:

> Within the scope of standard return requests with complete data, customers receive an eligibility decision within one business day. Cases requiring goods inspection or exception approval are routed to the right responsible group with clear status and waiting reason.

Once baseline data exists, the organization can add the percentage of standard requests decided on time, median processing time, percentage of decisions revised, and loss rate from improper returns. These metrics evaluate results without incentivizing staff just to close tickets quickly.

### 3.4. Placing the Three Perspectives Side by Side

| Aspect | Discovery Result |
|---|---|
| Current state | Support intakes via hotline, staff check manually, warehouse verifies, data tracked via shared sheet, outcome communicated to customer |
| Active policy | Intake deadline, product condition criteria, defective item handling, exception approval authority |
| Goal | Shorten decision time for standard requests; clearly track cases needing inspection or approval |
| Gap to address | Fragmented data, reliance on manual verification, lack of unified statuses, unclear processing time measurement |

Separating the three perspectives shows the problem may lie in data quality, handoff points, decision authority, or trackability. Only after understanding these causes does the team have a basis to evaluate solutions like automated eligibility checks, warehouse integration, or adding processing statuses.

## 4. Discovery and Verification Workflow

### Step 1: Select a Concrete Business Scope

Do not start with overly broad questions like "how does the return process work?". Define start point, end point, transaction type, channel, and participating teams. You can start with a common case and then expand to exceptions.

Clear scope ensures parties talk about the same kind of work. If returns due to buyer's remorse and returns due to store shipping errors follow different policies, record them as separate branches.

### Step 2: Gather Evidence of Current State

Combine interviews with observation and real data. Ask participants to recount a recently handled case rather than describing an ideal workflow. Trace that case from occurrence to completion, including off-system steps.

Clearly record what is an observed event, what is an interviewee's opinion, and what is a team assumption. When contradictions arise, preserve both versions along with their information sources for continued verification.

### Step 3: Mark Decision Points

In the workflow, locate where operators must pick a processing path. For each point, record inputs, criteria, authorized person, outcomes, and exception handling.

A simple decision table can help expose unclear rules:

| Condition | Expected Outcome | Deciding Person or Role | Needs Verification |
|---|---|---|---|
| Within deadline and item meets condition | Accept standard request | Support staff or system per authority | Is additional product category checking needed? |
| Incorrectly delivered or damaged item | Route to delivery error handling policy | Support team per regulation | What evidence is accepted? |
| Missing data or exception present | Escalate for review | Authorized manager | What are the response SLA and approval limits? |

The table above only illustrates how to ask questions, not a default policy for every enterprise. Actual rules must be confirmed with domain experts.

### Step 4: Clarify Policies and Conflicts

Cross-check staff explanations against regulations, contracts, forms, system configurations, and sample transactions. Identify which policies are active, which are outdated, who can change them, and where exceptions are recorded.

If two departments apply different criteria, do not merge them into an average rule. Investigate whether the difference comes from scope, channel, customer type, effective date, or an unresolved conflict.

### Step 5: Define Goals and Measurement

Ask stakeholders what needs improvement and why. Distinguish goals from proposed solutions. Then define baseline metrics, target levels, deadlines, and quality guardrails.

For example, reducing processing time needs to pair with decision accuracy rate and request reopen rate. Measuring speed alone may incentivize closing records early even though the customer's issue remains unsolved.

### Step 6: Re-Verify with Concrete Scenarios

Bring the descriptions of current state, policies, and goals back to domain experts. Use normal cases, boundary cases, and exception cases. Ask whether each case is described accurately, which rules remain vague, and who holds authority to confirm.

A model is only valuable when people who understand the business recognize their work in it and can point out inaccuracies.

## 5. Questioning Techniques to Avoid Mixing Facts

| Purpose | Recommended Question | Follow-Up Question |
|---|---|---|
| Understand current state | "The most recent time, how did you handle this case?" | "Is there a record or example we can review together?" |
| Find exceptions | "When information is missing or two systems disagree, what happens?" | "Who handles it and where is the result recorded?" |
| Find policies | "What criteria make a request accepted or rejected?" | "Where is the rule documented, who approves it, and what exceptions exist?" |
| Check enforcement | "Is this rule applied the same way across all channels?" | "Are there cases done differently, and why?" |
| Clarify goals | "If the change succeeds, what will customers or staff notice?" | "Which metric measures it, and what is the current number?" |
| Separate goal from solution | "What outcome led you to propose this feature?" | "Without that feature, how else could the desired outcome be achieved?" |

Avoid leading questions like "Should the system auto-approve everything?". That question presupposes a solution and can cause respondents to overlook important constraints. Ask about decisions, criteria, and outcomes first.

## 6. Note-Taking to Preserve Information Provenance

A discovery record should let readers tell which statement describes current state, which is policy, and which is goal. You can use the following structure per finding:

| Field | Content to Record |
|---|---|
| ID | Unique reference code for the finding |
| Type | Current activity, active policy, proposed policy, goal, or assumption |
| Statement | One short, clear, verifiable sentence |
| Scope | Transaction type, channel, group, or effective timeframe |
| Source | Confirming person, document, record, or observation |
| Example | Illustrative case or counter-example |
| Confidence level | Confirmed, disputed, or lacking evidence |
| Confirming owner | Role responsible for confirming content |
| Open questions | Information needing clarification and assigned owner |

Example entry:

| Type | Statement | Source and Status |
|---|---|---|
| Current activity | Support staff log return requests in a shared tracking sheet after finding the order | Observed three records; confirmed within call-center channel scope |
| Active policy | Standard return requests must be submitted within seven days of delivery | Policy document; need to confirm active version |
| Goal | Standard requests receive eligibility decision within one business day | Proposed by business owner; need to agree on baseline and scope |

Do not delete a finding when dissenting views exist. Clearly record who voiced the view, the scope they spoke of, and available evidence. Preserving differences helps the team spot questions needing decision instead of hiding them under an illusion of consensus.

## 7. Common Confusions

### Confusing Documented Workflow with Actual Activity

Documentation can be outdated or describe the standard workflow while staff handle many exceptions. Trace real transactions and record gaps between regulations and practice.

### Confusing Habit with Policy

A staff member who always calls a manager before proceeding might be following policy, or might only be doing so because the system lacks information. Verify basis, authority, and applicability scope before turning that behavior into a rule.

### Confusing Written Policy with Active Policy

A document may not be updated, communicated, or enforced anymore. Check owner, version, effective date, and real examples.

### Confusing Goal with Feature

"Have a dashboard," "auto-send email," or "integrate warehouse system" are solution ideas. Find the business outcome that feature needs to support, then evaluate solutions.

### Setting Goals Without Guardrail Metrics

Increasing processing speed can increase errors or risk. Examine outcome metrics alongside limits on quality, compliance, cost, or experience.

### Merging Different Policies into One Generic Rule

Transaction types, customer groups, or regions may carry different conditions. Keep scope and effective dates clear so the model does not apply the wrong rule.

### Rushing into Software Model Design

Before agreeing on terms, scope, and policies, creating entities, services, or technical states too early easily freezes an unverified understanding. Finish discovery and clarify disagreements before moving into tactical design.

## 8. Connection to Domain-Driven Design

DDD aims to build a domain model reflecting verified business understanding. Separating current state, policies, and goals directly supports this process:

- **Ubiquitous Language:** parties agree on the meaning of terms like "return request," "eligible," "exception," "received," and "refunded." The same word should not be used for multiple distinct states without explanation.
- **Domain Discovery:** current state shows ongoing work and events; policy shows business logic behind decisions; goals show why change is needed.
- **Strategic Design:** differences in policies, responsibilities, and language across teams can be signals to examine domain or bounded context boundaries. Do not deduce bounded contexts solely from an org chart.
- **Tactical Design:** after policies are confirmed, the team decides how to represent concepts and rules in the domain model, such as entities, value objects, aggregates, or domain services. Whether a policy becomes a separate object or service depends on actual responsibilities and rules in the domain.
- **Domain Event:** events like "Return Request Submitted" or "Return Request Approved" describe what happened. Events help reconstruct business flows, though an event name alone does not explain which policy caused the decision.

The relationship between the three perspectives can be visualized as follows:

~~~mermaid
flowchart TD
    A["Observe work and real cases"] --> B["Describe current activity"]
    C["Regulations, criteria, and authority"] --> D["Verify policies"]
    E["Needs and outcomes to achieve"] --> F["Define goals"]
    B --> G["Compare gaps and problems"]
    D --> G
    F --> G
    G --> H["Align business understanding"]
    H --> I["Form basis for domain model and design"]
~~~

A desired outcome does not automatically become policy. The organization may need to change policy to reach the goal, yet that change must be decided by someone with authority. Likewise, the software model should not represent a rule as active if parties are still debating its validity.

## 9. Output Template After a Discovery Round

Before concluding a discovery round, the team should have at a minimum:

1. **Investigation scope:** start point, end point, case types, and participating groups.
2. **Current-state description:** steps, roles, information, events, handoff points, and exceptions with evidence.
3. **Policy list:** content, scope, source, authorized owner, effective date, and unresolved points.
4. **Desired outcomes:** beneficiaries, results, baseline metrics, target levels, deadlines, and constraints.
5. **Gaps and problems:** where current state or active policies fail to meet goals.
6. **Assumptions and open questions:** unverified content, confirming owners, and next steps.

A short template can be used in working sessions:

~~~text
Scope:

CURRENT ACTIVITY
- Triggering event:
- Participating roles:
- Actual steps:
- Exceptions and handling:
- Evidence:

POLICY
- Decision to make:
- Criteria and rules:
- Authorized person:
- Source and effective date:
- Exceptions or conflicts:

DESIRED OUTCOME
- Beneficiary:
- Outcome to achieve:
- Baseline and target metrics:
- Deadline:
- Constraints to preserve:

GAPS AND OPEN QUESTIONS
- Confirmed problems:
- Assumptions to verify:
- Person accountable for confirmation:
~~~

## 10. Self-Check Criteria

A discovery result is clear enough to advance to modeling when readers can answer:

- Is the current-state description grounded in real cases or data?
- Has the formal workflow been distinguished from how work is actually carried out?
- Does each policy have a scope, source, and authorized confirming owner?
- Are places where policy and practice diverge documented?
- Does the goal describe a business outcome or merely list proposed features?
- Are there metrics or data collection plans to evaluate progress?
- Are assumptions, contradictions, and open questions made explicit?
- Do stakeholders share the same understanding of key terms?

If not yet answerable, continue discovery or clearly note the level of uncertainty. A good domain model begins with an honest understanding of the business: what is happening, on what principles decisions rest, and what outcome the organization wants to achieve.
