# Customer Collaboration over Contract Negotiation

## 1. What Does This Agile Value Say?

One of the four values of the Agile Manifesto is:

> **Customer collaboration over contract negotiation**.

The word **"over"** expresses a **priority when choosing**, not an order to abolish the second half. The Agile Manifesto affirms that the items on the right still have value, yet values the items on the left more. Therefore, **negotiating and executing contracts remain necessary**, while **ongoing collaboration** helps parties understand the problem together, validate solutions, and adjust decisions to create real value.

In software development, contracts typically define responsibilities, rights, scope, cost, timelines, security, ownership, quality levels, and change-handling procedures. However, no contract automatically guarantees the team fully understands user needs from the start. A product can fulfill a signed set of requirements to the letter and still fail to help users do their job well.

**Core message:** Maintain a working relationship in which the customer and development team communicate, observe real software, and make decisions as new information emerges, within agreed commitments and decision authority.

This value ties into the broader goal of Agile: **adapting through early feedback, delivering valuable software incrementally, and continuous improvement**. It is also the basis for practices such as user stories, product backlogs, Sprint Reviews in Scrum, or the feedback loops of Kanban and XP to work effectively.

## 2. Who Is the "Customer" and What Is "Collaboration"?

In a software project, the "customer" is not necessarily only the person who signs the contract:

| Role | Perspective and Primary Contribution | What to Keep in Mind |
| --- | --- | --- |
| **Buyer / Sponsor** | Budget, investment goals, commercial constraints | May not use the product daily |
| **End user** | Real workflow, pain points, usage behavior | Feedback must be observed and verified; do not treat one person's view as representative of all |
| **Business representative / Domain expert** | Operational rules, edge cases, acceptance conditions | Clarify decision authority versus advisory input |
| **Product Owner (in Scrum)** | Maximizing product value, accountable for effective Product Backlog management | Accountable for backlog decisions, not by default authorized to re-sign contracts |
| **Development team** | Feasibility, quality, estimation, technical options | Must proactively ask questions and offer evidence-based critique, not merely take orders |

Roles may be held by one person or several people. What matters is clarifying **who supplies information, who prioritizes work, who accepts outcomes, and who has authority to change commercial commitments**. Confusing these authorities easily leads to promises made beyond one's mandate.

**Collaboration** is a two-way activity with shared responsibility for the product goal:

- **Clarifying the problem together:** what difficulty are users facing, and why is it worth solving?
- **Evaluating options together:** does a prototype, user story, or running slice of software meet the need?
- **Handling new information together:** how does feedback or a shift in the business environment affect priorities?
- **Agreeing on trade-offs together:** how do time, scope, cost, risk, and quality shape decisions?
- **Verifying outcomes together:** does the software truly improve users' work, or has it only checked off a task list?

Collaboration does not mean the customer can demand any change without considering impact. Nor does it mean the development team must accept every idea. Both sides must communicate transparently, rely on evidence, and make decisions within proper authority.

## 3. How Does a Contract-Only Mindset Differ from Collaboration?

Suppose a company hires a team to build a service booking system. The initial contract describes screens for choosing a date, picking a time, and sending a confirmation email. After trying the first version, users frequently pick wrong times because many slots are already full yet still appear in the list.

**If relying strictly on the initial text**, a conversation might go like this:

> **Customer:** "Users keep picking unavailable times. Can we show only available slots?"  
> **Development team:** "The signed document didn't specify this. We built all three screens; changing it requires a change request."  
> **Result:** Both sides argue over wording before examining whether the product actually helps book appointments successfully.

**If prioritizing collaboration**, the team still logs change requests when needed, yet the conversation starts from the problem:

> **Customer:** "Users are picking wrong times. Successful booking rates are low."  
> **Development team:** "Let's review the data together and test a rule showing only truly available slots. This could replace the list-sorting work currently planned. Let's assess the impact on the delivery schedule and agree on the change under the contract before committing."  
> **Expected result:** Both sides pick a feasible direction, record the decision, update priorities, and re-verify with users.

The difference **does not lie in whether minutes or change requests are written**. It lies in how both sides approach disagreement: seeking a valuable product outcome first, then handling the necessary commercial and procedural implications.

### Comparison Table

| Dimension | Focusing Only on Negotiation and Literal Text | Prioritizing Customer Collaboration |
| --- | --- | --- |
| Goal of discussion | Prove which side followed what was written | Clarify shared goals, current needs, and useful outcomes |
| Handling new info | Treat any deviation from initial docs as an obstacle | Treat feedback as data to evaluate and adjust sensibly |
| Progress | Measured mainly by items listed in scope | Combines progress with usability value, quality, and completion |
| Customer's role | Mainly provides initial requirements and signs off at the end | Regularly participates in feedback, prioritization, and validating expectations |
| Change management | Easily turns into blame over accountability | Evaluates impact, decision authority, and records clear agreements |
| Risk | May deliver exactly per docs while missing real needs | May lose scope control without transparent principles and boundaries |

The two columns describe **behavioral tendencies**, not rigid classifications of organizations or contract types. A project with a strict contract can still collaborate very well.

## 4. Why Is Early Feedback More Valuable Than Trying to Predict Every Requirement?

Software requirements contain many assumptions: how users will interact, what workflow exceptions exist, whether real data fits, and whether business goals will shift. Even a carefully prepared document cannot completely eliminate uncertainty.

A short collaboration cycle can follow this sequence:

~~~mermaid
flowchart TD
    A["Agree on problem and goal to improve"]
    B["Select a small valuable slice from backlog"]
    C["Build, integrate, and test"]
    D["Review real product and usage data together"]
    E["Evaluate feedback, impact, and priority"]
    F["Update decisions and plan"]
    A --> B --> C --> D --> E --> F --> B
~~~

For instance, a team wants to shorten booking time. Rather than designing the entire system and waiting for final acceptance, the team delivers the flow **view open slots → pick a time → confirm** early. The customer and users try this flow, discover double-booking edge cases, adjust validation rules, and then build cancellation capabilities. Every delivery of a usable part is an opportunity to gather feedback and reduce the risk of investing in the wrong direction.

Collaboration creates value when **feedback leads to concrete decisions**: staying the course because evidence supports it, revising the current solution, re-ordering priorities, or stopping an idea that lacks sufficient value. Holding many meetings without changing decisions or understanding is not a sign of success.

## 5. Turning Collaboration into Concrete Activities

### 5.1. Align on Goals and Measurable Outcomes

Before debating "which screen to build," clarify **the problem and outcome**:

| Question | Example for the Booking System |
| --- | --- |
| Who needs support? | People trying to book appointments on mobile |
| What obstacle are they facing? | Frequently selecting already-full times and having to retry |
| What is a useful outcome? | Users see valid slots and book successfully |
| How can it be observed? | Booking success rate, unavailable-slot selection rate, task-testing feedback |
| Key constraints? | No double-booking; protect personal data; meet operating hours |

Metrics must fit the context and have agreed measurement definitions. A team might use an exploratory target, such as reducing how often users pick full slots, without inventing a percentage target and treating it as a customer-approved commitment.

### 5.2. Use User Stories to Open the Conversation

A brief user story frames the discussion about the need:

> **As** a person booking an appointment, **I want** to see only time slots that actually have openings, **so that** I don't waste effort selecting a time that cannot be confirmed.

This is the starting point for conversation, not a replacement for full requirement clarification. The team and customer representatives discuss scenarios together:

- When two people book the last remaining slot simultaneously, how does the system respond?
- Can a slot be temporarily held while the customer fills out details?
- If booking fails, what error message and next step does the system show?
- Is "available" determined at view time or confirmation time?

After discussion, the team writes testable **acceptance criteria**. For example:

~~~gherkin
Feature: Book an available time slot
  Scenario: Slot is booked by someone else before confirmation
    Given one user is viewing the 09:00 slot
    And another user has just successfully booked the last capacity at 09:00
    When the first user confirms booking the 09:00 slot
    Then the system does not create a duplicate booking
    And notifies that the time slot is no longer available
    And suggests reloading the list of available slots
~~~

This example only illustrates how to clarify desired behavior. Implementation details, data contention handling, and business rules must be verified by the team against the actual system.

### 5.3. Establish a Communication Cadence Around Running Software

A collaboration cadence can include:

1. **Before execution:** clarify goals, priorities, acceptance criteria, and decision-makers.
2. **During execution:** ask business questions immediately when an unclear case arises; avoid guessing silently for weeks.
3. **When a slice is complete:** review how the software runs with representative data or scenarios, collecting remarks and evidence.
4. **After feedback:** place changes into the backlog, assess impact, and agree on the next decision.
5. **After release into use:** observe actual behavior, incidents, and operational results; continue adjusting.

Customers do not need to attend every technical meeting. Ensure the right people with information and decision authority join **at the right moments**, alongside a Q&A channel when the team is blocked by business questions.

### 5.4. Record Decisions So Agreements Do Not Exist Only in Meetings

After a discussion affecting product scope or behavior, a brief note should answer: which option was chosen, why, who agreed, which priorities or commitments are affected, and when to review it. This can be attached to the user story, backlog item, meeting notes, or agreed change process.

This is especially useful when the customer spans multiple departments, implementation teams are distributed, or compliance requires a decision trail.

## 6. How to Collaborate When Contracts, Budgets, and Deadlines Still Apply

**A contract is a framework for cooperation, not a default barrier to Agile.** Commercial models and change control vary widely across projects. The examples below help identify the types of dialogue needed; they are not legal advice or recommendations for a specific contract template.

| Commitment Situation | What May Need to Stay Fixed | Room for Collaboration and Adaptation |
| --- | --- | --- |
| Fixed price, well-defined scope | Price, milestones, acceptance criteria, and change process | Clarify criteria, inspect outcomes regularly; adjust scope via valid formal agreement |
| Limited budget and deadline, reprioritizable scope | Maximum budget, timeline, mandatory quality level | Order backlog by value; discuss adding or deferring features |
| Time and materials | Unit rates, spend caps, approval mechanisms, reporting | Decide next items together based on each cycle's results |
| Projects with strict regulatory or safety rules | Security, access control, audit trails, acceptance standards | Experiment within permitted bounds; verify compliance evidence together |

Even when a change is accepted from a product standpoint, it may still require approval under the contract or organizational policy. **The Product Owner decides Product Backlog order in Scrum; authority to amend a contract may belong to a different person or department.** One should never assume a verbal agreement during a Sprint Review automatically replaces commercial approval conditions.

### Collaborative Change-Request Workflow

Suppose a customer wants to add SMS appointment reminders, whereas the current plan only includes confirmation emails:

1. **Understand the value:** Does the customer want to reduce no-show rates, or are they merely proposing a specific technology?
2. **Propose options:** Can we improve email content first, test in-app notifications, or do we need to integrate an SMS provider?
3. **Assess impact:** Compare time, cost, data privacy, operations, vendor risk, and what work must be deferred.
4. **Decide with proper authority:** Agree on product priority; if it alters commitments, execute the approval or addendum per the active agreement.
5. **Update and verify:** Adjust the backlog, acceptance criteria, and plan; implement and measure results once a usable version exists.

This workflow lets both sides talk about **purpose and trade-offs** rather than just arguing "in scope or out of scope." Yet without mutual agreement or required approvals, the team must not unilaterally implement changes that could incur extra cost or breach commitments.

### Boundaries That Must Not Be Crossed

- **Quality and safety:** Customer feedback is never a reason to skip essential testing, security, or access control.
- **Cost transparency:** Avoid letting small incremental requests silently accumulate into an over-budget commitment nobody noticed.
- **Decision authority:** Distinguish advisors, prioritizers, acceptors, and contract-change approvers.
- **Traceability:** Changes affecting data, audits, or legal requirements must be logged through appropriate processes.
- **Professional relationship:** Critique proposals using evidence; do not invoke "Agile" to force the other side to accept unconditional risk.

## 7. Customer Collaboration in Scrum, Kanban, and XP

Agile values provide overarching direction, while Scrum, Kanban, and Extreme Programming (XP) offer distinct practices.

### Scrum: Inspecting Outcomes and Adapting with Stakeholders

In Scrum, the **Product Owner** is accountable for maximizing product value and managing the Product Backlog effectively. The **Sprint Review** gives the Scrum Team and stakeholders an opportunity to inspect Sprint outcomes, discuss what changed in the environment, and determine appropriate next steps. The Review may lead to adjusting the Product Backlog.

Therefore, the Sprint Review should not be turned into a formal presentation where the customer only views slides and signs off. There must be actual product or results to discuss, questions about value, and actionable decisions. The **Definition of Done** represents the quality standard for work to become an Increment; it does not equate to every commercial acceptance formality.

### Kanban: Gathering Feedback and Continuously Tuning Workflow

Teams applying Kanban typically visualize work, limit work in progress (WIP), track flow, and adjust working policies. They can hold *replenishment* sessions to discuss priorities, or service/product reviews to evaluate feedback and delivery capability.

Customers can join appropriate decision points; the team does not necessarily wait until a Sprint ends to clarify needs or deliver finished pieces.

### XP: Frequent Customer Involvement and Clear Test Criteria

XP emphasizes fast feedback and engineering practices such as automated testing, continuous integration, small releases, and adaptable design. Having an accessible customer representative helps the team clarify business rules and define acceptance test examples together.

However, **frequent customer involvement** does not mean one person must be online 24/7. The team needs sufficiently fast feedback mechanisms and clear escalation paths for decisions.

## 8. Measuring Collaboration Quality by Impact

Meeting frequency or message counts do not tell whether collaboration is effective. Instead, teams can track:

| Dimension | Observable Signals | Questions for Analysis |
| --- | --- | --- |
| Understanding needs accurately | Major business edge cases uncovered early; clarity of acceptance criteria | Are there fewer major surprises late in development? |
| Feedback quality | Time from question to decision; hypotheses validated | Does feedback arrive in time to change decisions? |
| Usage value | Task completion rate, feature adoption, reduction in user-journey errors | Do users achieve better outcomes after delivery? |
| Delivery flow | Cycle time, lead time, blocked items, frequency of delivering usable parts | Is waiting for requirement clarification impeding workflow? |
| Commitment control | Change decisions recorded; scope/budget impacts made transparent | Do both sides share the same view of priorities and limits? |

Numbers must be read in context. "Few change requests" is not necessarily good if the customer gives no feedback due to lack of product access; "many changes" is not necessarily bad if it reflects controlled learning that avoids building the wrong thing.

## 9. Common Misconceptions

**Misconception 1: "Agile needs no contracts."** False. Contracts, agreements, and acceptance criteria remain vital to protect interests, define responsibilities, and resolve disputes. Agile values simply require not letting arguments over wording overshadow the shared goal of creating a fit-for-purpose product.

**Misconception 2: "The team must build whatever the customer asks."** False. The team must evaluate value and feasibility together; both sides negotiate priorities and trade-offs based on data, shared goals, and constraints.

**Misconception 3: "Holding a Sprint Review means we are collaborating."** False. Collaboration happens only when feedback is understood, influences decisions, and is recorded. A slide presentation without substantive discussion rarely yields much insight.

**Misconception 4: "We only need to ask the contract signer."** Insufficient. Buyers, users, and operators may have different needs. You need the right information sources and clear authority for each decision type.

**Misconception 5: "A verbal agreement in a meeting changes scope immediately."** Not necessarily. Changing the backlog and changing commercial terms are two actions that may require different approval levels.

**Misconception 6: "Once feedback arrives, we must always act on it."** No. Feedback is input for consideration; the team must weigh representativeness, cost, risk, and product goals. Sometimes the right decision is not to change.

## 10. Practical Scenario

A team is developing an online learning platform under a contract with a fixed budget and delivery date. The prioritized backlog contains: course search, course enrollment, payment, and creating a favorites list.

After trying course search, learners report not knowing which courses match their skill level. The customer representative wants the team to add a skill-level filter in the very next cycle. The team estimates that building the filter would delay the favorites feature; there is not yet data on cost or impact on contractual acceptance criteria.

**Prompt:** You are a member of the development team. Propose an approach following the value "Customer collaboration over contract negotiation."

Suggested steps:

1. **Understand the problem together:** Observe learners choosing courses; clarify whether they need a skill-level filter, course recommendations, or clearer course descriptions.
2. **Test a small solution:** Use a prototype or thin slice to test the hypothesis "filtering by level helps learners pick the right course."
3. **Clarify trade-offs:** Estimate cost, complexity, and impact of deferring the favorites feature; check contractual commitments.
4. **Make transparent decisions:** Choose an option with the backlog owner; seek commercial approval if contractual terms require modification.
5. **Deliver and keep learning:** Update user stories, acceptance criteria, and plans; verify whether learners find suitable courses better.

**Further discussion:** If the customer wants both the new filter and all old features without changing the deadline or budget, what should the team do? An appropriate response is to **present options and verifiable consequences**, state quality constraints clearly, and align with authorized decision-makers on scope, budget, or delivery schedule. The team should not silently drop tests, commit to unagreed overtime, or refuse discussion just because "it is not in the contract."

## 11. Takeaways

- **Customer collaboration** helps both sides discover needs, review working software, and adjust decisions together as new information appears.
- **Contract negotiation** still holds value for clarifying responsibilities and commitments; Agile prioritizes collaborative partnership over strictly policing wording.
- **Early feedback** matters when tied to decisions: refining user stories, reprioritizing the backlog, improving the product, or retiring invalid assumptions.
- **Decision authority and boundaries must be transparent**: giving product feedback, accepting features, and approving contract amendments may belong to different roles.
- **The best measure** is whether the product helps users achieve better outcomes within agreed boundaries.

When disagreements arise, begin with the question: **"What problem are we trying to solve together, what evidence do we have, and which option creates the best value within current constraints?"** That question turns the Agile mindset from a slogan into an actionable way of working together.
