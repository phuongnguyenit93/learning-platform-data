# Agile Principle 1: Prioritizing Customer Satisfaction Through Early and Continuous Delivery of Valuable Software

In **AGILE_DEVELOPMENT**, the foundation of adaptive software development is understanding **who we are creating value for**, **how we know that value has materialized**, and **when the recipient can use or validate it**. The first Agile principle states this priority very clearly:

> **Our highest priority is to satisfy the customer through early and continuous delivery of valuable software.**

This is the expression of Principle 1 among the 12 principles behind the Agile Manifesto: *"Our highest priority is to satisfy the customer through early and continuous delivery of valuable software."*

The principle does not ask the team to "build as many features as fast as possible" or continuously put software of insufficient quality into use. It asks the team to discover what is useful to the customer, create working software, put the software in front of people who can evaluate it, learn from the results, and continue delivering value. This lesson explores the first principle in depth; user stories, backlogs, Scrum, Kanban, XP, and workflow metrics are used as **means to carry out the principle**, not goals that replace customer satisfaction.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the four components of the principle: **satisfied customer**, **valuable software**, **early delivery**, **continuous delivery**.
2. Distinguish **outputs** (features built) from **outcomes** (user problems solved) and identify assumptions that need validation.
3. Break a large requirement into **value slices** that can be tested, tried out, and learned from in each cycle.
4. Sketch a delivery-and-feedback cycle including goals, backlog, completion conditions, testing, delivery, feedback, and adjustment.
5. Choose appropriate signals to evaluate value, satisfaction, and feedback speed without turning release counts or story counts into ends in themselves.

## 2. Understanding the First Principle Accurately

### 2.1. Who Is the "Customer"?

In a product, **the payer**, **the buyer/decision-maker**, **the end user**, **the operator**, and **those impacted** can be different people. The team needs to identify their roles before setting the goal of "satisfying the customer."

For example, with a vehicle maintenance booking application:

| Stakeholder | Typical Desire | How to Validate |
| --- | --- | --- |
| Garage owner (product sponsor/buyer) | Reduce booking phone calls, schedule time slots efficiently | Staff time spent on booking; number of appointments needing manual re-entry |
| Vehicle owner booking maintenance (end user) | Know available slots, book quickly, receive clear confirmation | Booking completion rate; trial-use experience |
| Reception staff (operator) | No two customers booked into the same slot, easy to spot new bookings | Double-booking errors; number of manual schedule edits |
| Engineering and support team | System easy to operate, changeable with minimal defects | Error signals, ability to test and deploy safely |

You should not ask only one person with the title "customer" and treat that as the whole truth. For instance, the garage owner wants revenue reports added, while booking customers cannot find where the confirm button is. The team needs to discuss priorities, identify who faces the primary problem, and make the evidence behind decisions explicit.

**Satisfaction** is a perception and result accumulated over time. A stakeholder saying "this idea is great" in a meeting does not prove users can complete the task or will continue using the product. The team needs to combine behavioral observation, direct feedback, and outcome metrics.

### 2.2. What Is "Valuable Software"?

Software is valuable when it **helps someone achieve a useful outcome** under real operating conditions. Value can be saving time, reducing errors, increasing accessibility, supporting a decision, reducing risk, increasing reliability, or creating a new service.

Consider these scenarios:

- The team finishes 12 screens, but customers still cannot book an appointment because data cannot be saved yet: **high output, limited usable value**.
- The team finishes one flow—select time slot → enter minimal info → confirm—tested and tried by customers: **less output, but the core assumption can already be validated**.
- The team releases the booking feature, but double-bookings occur, forcing customers to wait at the garage: a feature was delivered, yet **value is reduced by defects and a poor experience**.

Value must come with quality sufficient for use within the agreed scope. A feature that leaks data, loses information, behaves confusingly, or frequently goes down can erode trust faster than the benefit it provides.

### 2.3. "Early" Means Early Evidence, Not Pushing Risk onto Customers

**Early delivery** means shortening the interval from forming a hypothesis to having a usable version of the software that customers or their representatives can use and evaluate. The product does not have to contain every feature on the first release.

Delivery scope depends on risk level:

- A simple flow can be offered to a limited test group of customers in the very first week.
- Features involving payments, privacy, or critical data may require security, correctness, and recovery checks before broad release.
- When opening to real users is not yet possible, a trial environment with appropriate scenarios and data still helps gather initial feedback; the team should explicitly note that this type of evidence **does not replace** real-world usage data.

"Early" is relative to context and risk, but the question to ask regularly is: **How can we obtain reliable feedback sooner?**

### 2.4. "Continuous" Means a Cadence of Delivering Value and Learning

**Continuous delivery** in the Agile principle means bringing subsequent increments of value to customers **steadily and frequently enough to adapt**. There is no rule that a version must be released every single day; the delivery cadence depends on the product, deployment capability, and risk level.

Distinguish these terms:

| Concept | Meaning | Does It Guarantee the Customer Receives Value? |
| --- | --- | --- |
| Completing a technical task | A piece of coding work is done | Not necessarily; it may not yet create usable behavior |
| **Increment** | A usable product increment meeting quality standards | Has potential to create value and can be verified |
| **Deployment** | Putting a version into an operational or test environment | Not necessarily; customers may not yet have access to the feature |
| **Release** | Making a capability available to a target user group | An opportunity to deliver value and get feedback; outcomes still need to be measured |
| **Continuous Delivery** (engineering practice) | Keeping software always in a state that can be safely released when needed | Supports early delivery, but does not by itself guarantee customer satisfaction |
| **Continuous Deployment** (engineering practice) | Automatically releasing qualified changes to production | Not a mandatory requirement of the Agile principle |

A team can deploy code frequently while keeping a feature behind a **feature flag** or releasing it to a small cohort. What matters is designing a feedback cadence that is fast enough, controlled, and aligned with expected quality.

## 3. Why Does Delivering Early and Frequently Increase Customer Satisfaction?

Software is typically developed under conditions of **uncertainty**: the team does not know for sure which requirements are truly needed, which interactions cause friction, how long development will take, or whether dependent parts will integrate as expected.

When a team waits until the end of a project to hand over the entire product to the customer, they may discover too late that they misunderstood priorities. Small delivery cycles help:

1. **Test needs:** users respond to what they can see and experience, rather than merely imagining from documents.
2. **Reduce the cost of change:** when the scope already built is still small, changing direction is usually easier than modifying an entire tightly coupled system.
3. **Identify technical risks:** repeated integration, testing, and deployment reveal issues gradually.
4. **Create benefits before the product is complete:** customers can use one useful capability while the team continues building others.
5. **Maintain evidence-based dialogue:** the team and the customer jointly inspect observed results, then update priorities.

~~~mermaid
flowchart LR
    A[Understand the problem and value hypothesis] --> B[Select a small slice]
    B --> C[Build and test]
    C --> D[Deliver safely for trial use]
    D --> E[Observe behavior and ask for feedback]
    E --> F[Evaluate outcomes and adjust the backlog]
    F --> B
~~~

This loop does not guarantee every delivery will satisfy the customer. Sometimes feedback shows a hypothesis is wrong. Discovering a wrong hypothesis early is still valuable because it helps the team stop investing in low-benefit directions.

## 4. Running Scenario: Improving Vehicle Maintenance Booking

A small garage currently logs appointments by phone and paper notebook. Customers have to call during business hours, and staff sometimes book two appointments into the same slot. The garage owner asks to "build a full app with customer profiles, loyalty points, payments, notifications, reporting, and inventory management."

If the team starts with that entire list, it may take weeks just to confirm whether users can book an appointment on their own.

### 4.1. Form a Value Hypothesis Instead of Assuming the Solution Is Right

Together with the garage owner, the team states a hypothesis:

> If customers can see genuinely available time slots and book on their phones, they will need to call less; staff will do less manual entry and double-bookings will drop.

The hypothesis leads to questions to explore:

- Do customers usually know the exact service needed, or do they need consultation first?
- Are time slots fixed-duration, or do they depend on service type, available mechanics, and equipment?
- When a customer does not show up, how does the garage handle the open slot?
- Do customers need confirmation via screen, SMS, or another channel?
- Must staff approve requests before confirmation?

Important business rules should not be designed from developer assumptions. Before the first delivery cycle, the team must clarify at least how the garage manages capacity to avoid misallocating slots.

### 4.2. Choose the First Behavior Customers Can Use

The first item could be:

> **As** someone wanting vehicle maintenance, **I want** to view available time slots and submit a booking request, **so that** I can proactively choose a suitable time without calling.

Illustrative acceptance criteria:

~~~gherkin
Scenario: Customer successfully books an available slot
  Given the Saturday 09:00 slot has 1 opening left
  When the customer selects that slot and submits valid information
  Then the system records exactly one booking request
  And displays the booking code along with confirmation status

Scenario: Do not accept bookings beyond capacity
  Given the Saturday 09:00 slot has no openings left
  When the customer attempts to select that slot
  Then the system does not create a new appointment
  And prompts the customer to choose another slot
~~~

The business behavior also needs agreement: is an appointment **automatically confirmed**, or only **recorded as a request pending approval**? The result screen must use accurate wording. A "received" request must not be displayed as "confirmed" if the garage still has to verify it.

### 4.3. Slice Scope to Test and Gather Feedback

| Trial Cycle | Usable Slice | Who Provides Feedback? | Key Question |
| --- | --- | --- | --- |
| Cycle 1 | View available dates/times, submit request, and receive clear result | A group of trial customers and reception staff | Can customers complete the flow? Is the data accurate? |
| Cycle 2 | Look up, reschedule, or cancel according to agreed policy | Customers who booked, dispatch staff | Can customers handle changes themselves? Do calls drop? |
| Cycle 3 | Appointment reminders via customer-consented channels, if demand is confirmed | Customers and garage owner | Do reminders reduce no-shows without being annoying? |
| Later cycles | Reporting, payments, loyalty points, or other features when prioritized with evidence | Garage owner and relevant user groups | Is the benefit large enough relative to cost and risk? |

This is an **illustrative plan**, not a mandatory schedule. If Cycle 1 shows customers struggle to understand maintenance packages, Cycle 2 may need to improve service descriptions before building rescheduling. Changing the backlog based on feedback is Agile behavior in action.

## 5. How to Identify the Smallest Valuable Slice to Deliver

Do not ask only "How many tasks can we split this work into?" Ask: **Does each slice complete a useful behavior that others can evaluate?**

### 5.1. Slice Along the User Journey

An ineffective split for the booking problem is:

1. Build the entire database.
2. Write all APIs.
3. Build the entire UI.
4. Test the booking behavior at the end of the project.

Those steps may be necessary implementation tasks, but individually none answers "Can a customer book an appointment successfully?"

Instead, select a **vertical slice**: time-slot selection UI, capacity check, booking persistence, and result display, along with necessary tests. The slice is narrower in business scope yet complete end-to-end along the usage path. Subsequent slices add new cases.

### 5.2. Prioritize by Value, Risk, and Learning Potential

Three questions help order the Product Backlog:

- **Value:** which item solves an important user pain point?
- **Risk/uncertainty:** which item holds a dangerous assumption that should be validated early?
- **Size:** which item is small enough to build, test, deliver, and get feedback on in a short cycle?

For example, upfront payment might bring revenue, but if the garage does not yet know whether customers will accept online booking, building payment immediately may create unnecessary cost. Conversely, without preventing double-bookings, the booking feature is not trustworthy: capacity management must go into the first slice.

A tentative backlog might be ordered as follows:

| Tentative Priority | Item | Value or Risk to Address |
| --- | --- | --- |
| 1 | View suitable slots, submit request, and show status | Test core usage behavior |
| 2 | Ensure bookings do not exceed capacity | Prevent schedule corruption and loss of trust |
| 3 | Allow staff to view and process new bookings | Ensure the garage's workflow actually operates |
| 4 | Customer lookup or cancellation per policy | Reduce manual outreach |
| 5 | Reminders via consented channels | Test potential to reduce no-shows |
| 6 | Detailed analytics, loyalty points, advanced payments | Build only once value and priority are confirmed |

In practice, items 1–3 may need to **appear together in the first trial** to form a valid flow. The table shows priorities to discuss; it does not imply each row must be a separate release.

### 5.3. MVP, Trial Version, and Increment Are Not the Same Thing

- **MVP (Minimum Viable Product)** is a way to validate a product hypothesis with the most reasonable effort and the necessary level of usefulness; it does not mean a sloppy build or one missing core safety requirements.
- **Trial version** can limit participants, scale, or data to gather feedback before broad release.
- **Increment** in Scrum is a usable stepping stone that meets the Definition of Done and moves the product closer to the Product Goal. An Increment may already be ready to release even though deciding when to announce it to all customers is a separate decision.

The team needs to name what it delivers accurately and state the validation scope clearly. A UI-only prototype helps check user comprehension, but does not verify risks like double-booking under concurrent requests.

## 6. Operating the Delivery and Feedback Cycle

### 6.1. Before Development: Agree on the Desired Outcome

A useful goal connects to a problem, a user group, and evaluation signals. For example:

> During a supervised trial, customers can independently choose a valid slot and submit a booking request; staff see the request with the correct status without re-entering information.

The team may set a **reference target** such as "at least 4 out of 5 trial users complete the task without guidance," but must treat this as a learning threshold in a small sample, **not statistical proof** about all customers. If trial users are picked from a highly tech-savvy group, results may not represent actual customers.

Before building, record:

1. Target users and the situation where they face the problem.
2. Hypothesis about behavior change or benefit.
3. How the software needs to behave to test the hypothesis.
4. Conditions that must be guaranteed for safe trial use.
5. Observed signals, who records them, and when results will be reviewed.

### 6.2. During Development: Build Quality In From the Start

A team aiming to deliver frequently needs to reduce testing and integration effort each time. Practices that can be combined from **XP** or modern engineering include automated tests for critical business logic, pair programming when appropriate, code review, frequent integration, refactoring code structure, and repeatable deployment pipelines.

For example, a Definition of Done for the booking slice might require:

- Functionality meets agreed acceptance criteria.
- Automated tests for the main path, full-slot case, and duplicate submission as designed.
- Checks for personal data access, schedule viewing permissions, and collecting only necessary data.
- Code reviewed and integrated; no known severe defects within the delivery scope.
- Deployment and error-observability mechanisms suited to the trial environment.
- Business representatives can view, understand, and evaluate the result.

**Definition of Done** is the shared quality standard for the Increment. **Acceptance criteria** describe specific behavior of each user story. A team cannot claim "value delivered" just because one developer ran the feature on their laptop.

### 6.3. At Delivery: Decide Usage Scope and Observation Approach

For a new feature, the team can release to a few volunteer customers, brief support staff, monitor error logs, and provide a feature toggle or fallback to the old process if issues occur. How a release happens depends on risk and operational conditions.

Each delivery should briefly answer:

| Question | Example of a Verifiable Answer |
| --- | --- |
| What capability did customers receive? | Customers select open slots and submit booking requests on mobile |
| Who used it? | Five customers participating in the initial guided trial |
| Did it operate safely? | Zero over-capacity bookings recorded in tested scenarios |
| What was the biggest feedback? | Some users did not understand that "request received" differs from "confirmed" |
| What did the team decide next? | Clarify status wording and staff confirmation flow before adding new notifications |

Do not hide trial limitations. Stating clearly what is currently supported and what is not helps maintain reasonable expectations, supporting long-term satisfaction.

### 6.4. After Delivery: Turn Feedback Into Decisions

Feedback should be tied to **situations and evidence**. "Customers don't like the UI" is harder to act on than "three out of five trial users missed the status banner, then asked staff if their booking was confirmed."

A short log can include:

| Field | Example |
| --- | --- |
| Observation | Three trial users did not notice the "pending confirmation" status |
| Impact | They were unsure whether they needed to call the garage again |
| Cause hypothesis | Status label is unclear and lacks a clear next step |
| Proposed change | Update message wording and state when the garage will respond |
| How to verify | Have another trial group complete the flow and ask how they interpret the status |

If users reveal an unexpected need, the team discusses with the Product Owner or priority decision-maker to **update the Product Backlog**. Do not assume every emerging request must be built; weigh value, evidence, cost, and impact on other users.

## 7. How to Measure Whether the Principle Is Being Practiced

No single metric proves "customers are satisfied." The team needs to combine **behavioral signals**, **direct feedback**, **quality**, and **delivery capability**.

### 7.1. Metrics Tied to User Value

| Signal | Question It Answers | Limitation to Remember |
| --- | --- | --- |
| Booking completion rate | How many people start and finish the flow? | Must distinguish technical errors from intentional user drop-off |
| Task completion time | Does the user spend excessive effort? | Should also observe friction points, not just averages |
| Calls requiring manual entry | Does the workflow reduce staff workload? | Customer volume or seasonal changes can affect numbers |
| Double/erroneous booking rate | Is the system reliable for core business rules? | Requires a clear definition of error and consistent data sources |
| Post-use feedback | Do customers understand, trust, and want to keep using it? | Surveys are subjective; questions must be neutral and contextualized |

Suppose an **illustrative trial** has 8 people, and 6 book without assistance. The observed rate is **6/8 = 75%**. That is a prompt to ask "where did the other two get stuck?", not sufficient basis to claim 75% of all customers can use it. Combining observation and interviews helps pinpoint what to improve.

### 7.2. Metrics for Feedback Speed and Workflow

The team can track:

- **Time from idea to useful feedback:** gap between forming a hypothesis and having evidence to decide. Start and end milestones must be agreed.
- **Lead time:** time from logging a request at an agreed starting point to completion per agreed definition.
- **Cycle time:** time spent actively processing an item from starting work until completion.
- **Throughput:** number of items completed within a time period.
- **WIP and work item age:** number of items in progress and how long each item has been waiting in the flow.
- **Release frequency and change failure rate:** shows capability to move quality software to users.

These metrics help spot bottlenecks; **they do not by themselves prove user value**. For instance, releasing ten times a day when nobody uses the new feature is not evidence of satisfaction. Conversely, having many users while recurring severe incidents occur cannot be considered sustainable success either.

### 7.3. Do Not Optimize a Single Number at All Costs

Common misconceptions:

- Counting **number of features** instead of problem-solving capability.
- Moving items to "Done" before meeting the Definition of Done.
- Increasing release count while ignoring defects and feedback.
- Measuring only page views without knowing whether users achieved their goal.
- Using velocity/story points to compare teams with different contexts and estimation conventions.
- Asking only the product buyer without observing users and operators.

When reviewing results, the team should look at **numbers alongside real usage stories**. If completion rate rises while complaint calls also rise, investigate before declaring success.

## 8. How Scrum, Kanban, and XP Support This Principle

Agile Principle 1 can be realized through many complementary approaches. Frameworks and practices do not replace understanding the customer:

| Approach | How It Helps Realize the Principle | What to Avoid |
| --- | --- | --- |
| **Product Backlog and user stories** | Express needs by value, prioritize, slice small for early feedback | Turning the backlog into a frozen list never revisited |
| **Scrum** | Sprint Goal keeps the team focused; Increment meets DoD; Sprint Review creates an opportunity to inspect outcomes and adapt | Demoing only slides or unusable work; treating Review as a status/achievement report |
| **Kanban** | Visualize workflow, limit WIP, resolve bottlenecks to shorten completion time | Pushing new work into the flow while existing items are stuck |
| **XP** | Testing, continuous integration, refactoring, and technical collaboration keep changes fast yet reliable | Sacrificing quality for short-term release speed |
| **Surveys, trials, and observation** | Provide evidence on experience, value, and satisfaction | Collecting feedback without changing decisions |

**In Scrum:** Sprint Review is an opportunity to inspect outcomes with stakeholders and adjust direction; Scrum does not mandate releasing only at the end of a Sprint. An Increment meeting DoD can be released earlier if appropriate.

**In Kanban:** the team can apply a pull policy when capacity opens up, delivering continuously through the flow without forcing every request into a Sprint. Frequent delivery is supported by limiting WIP and watching wait times.

**In XP:** automated testing and frequent integration lower the cost of each change, making small hypotheses easier to test. A fast release process that repeatedly breaks existing features works against satisfying the customer.

## 9. Difficult Scenarios and How to Decide

### 9.1. The Customer Wants Every Feature Immediately

**Scenario:** the garage owner believes the app is only valuable if booking, inventory, accounting, payments, and loyalty points launch together.

**Approach:** ask for the highest-priority business goal, point out unknown risks, walk through the customer journey together, and propose testing one complete slice. Agree upfront on what evidence will decide further investment. If legally or operationally mandatory features must ship together, do not strip them just to label the first build an "MVP."

### 9.2. Requirements Change Immediately After Release

**Scenario:** trial customers notice time slots do not reflect service types; many have to call back.

**Approach:** record the issue, measure impact, clarify slot rules by service type, and slice the fix into small deliverables. Prioritize fixing core defects over cosmetic features. Adjusting a plan based on evidence is not a sign of failure.

### 9.3. Not Yet Able to Open to Real End Users

**Scenario:** the system touches customer data or operational integrations not yet approved for public exposure.

**Approach:** gather feedback from business staff in a restricted environment using appropriate test data, verify security conditions, and prepare a phased rollout plan. The team must state the confidence level of the evidence and not equate "internal demo done" with "real users are satisfied."

### 9.4. Delivering Faster Increases Defects

**Scenario:** each feature release introduces double-booking bugs, eroding user trust.

**Approach:** temporarily reduce batch size of changes, identify root causes, strengthen tests and quality gates, adjust WIP limits and review practices. **Sustainable value delivery speed** requires defect control, not just shorter release schedules.

### 9.5. The Buyer Is Satisfied, but Direct Users Are Dissatisfied

**Scenario:** the garage owner likes the nice reports, while reception staff spend twice as long confirming appointments.

**Approach:** measure impact on operators as well, bring outcomes for all parties into the same prioritization conversation, and weigh operational costs. Software that polishes management metrics while creating heavy burden at the point of use may fail to deliver net value.

## 10. Group Workshop: Designing a Learning-Oriented Delivery Cycle

**Context:** a team of three developers, one garage representative, and two people role-playing trial customers. The team has at most one week to build a first version. This is an exercise timebox, not a standard deadline for all products.

### Task 1 — Clarify Value (15 minutes)

Write briefly:

1. Who is the primary user and what difficulty do they face?
2. What changes if the first version is useful?
3. What are two uncertain assumptions?
4. What evidence must be observed to validate them?

**Deliverable:** one goal statement, two falsifiable hypotheses, and corresponding measurements/observations.

### Task 2 — Write Stories and Slice (20 minutes)

Write at least three user stories using **"As a [role], I want [capability], so that [benefit]"**. Choose one story as the first slice with at least two acceptance criteria, including **one error or edge case**. Note only dependencies truly required for the trial.

**Deliverable:** a short prioritized backlog and one slice that can be demoed with working software.

### Task 3 — Design the Delivery Cycle and Quality Assurance (20 minutes)

Choose Scrum or Kanban to coordinate, then record:

- Cycle goal and Definition of Done.
- When a version will be ready for verification, who will test it, and in what environment.
- Key tests, how defects are detected, and a handling plan if the feature has issues.
- Feedback channel, who synthesizes it, and the discussion to decide the next priority order.

**Deliverable:** a plan from starting the story to receiving feedback, not just a coding plan.

### Task 4 — Read Simulated Feedback and Pivot (15 minutes)

The instructor or a member provides simulated feedback:

> Out of six trial users, four completed booking, but three did not know whether their appointment was confirmed or only submitted as a request. Reception staff reported many customers still called to verify.

The team needs to:

1. Separate **observations** from **cause hypotheses**.
2. Propose one small improvement and how to validate it.
3. Explain why that improvement should or should not be prioritized over waiting stories.
4. State how the small sample size limits conclusions.

**Deliverable:** one evidence-based backlog decision and one next feedback experiment.

### Task 5 — Self-Assessment (10 minutes)

Mark each criterion as **unclear**, **adequate**, or **strong**:

| Criterion | Unclear | Adequate | Strong |
| --- | --- | --- | --- |
| Identify value recipients | Only mentions generic "customer" | Identifies primary user and problem | Addresses differing needs of buyer, users, and operators |
| Define valuable software | Counts screens and tasks | Describes useful usable behavior | Links behavior with outcomes and quality risks |
| Early delivery | Waits to build entire system | Has small slice meeting DoD | Has safe testing approach, scoped rollout, and learns from feedback |
| Continuous delivery | Only one final demo | Has validation and backlog adjustment loop | Has suitable delivery cadence, defect policy, and continuous improvement |
| Evaluate satisfaction | Counts releases | Tracks behavioral signals and feedback | Recognizes data limits, combines value, quality, and workflow |

A team achieves the lesson's goal when it can **deliver a useful behavior, know who tried it, understand what difficulties they faced, and make the next decision based on evidence**. Completing every Scrum ceremony or having a neat Kanban board cannot replace this capability.

## 11. Checklist for Real-World Projects

- [ ] The team clearly identifies users, decision-makers, and those impacted.
- [ ] There is an outcome goal for customers, not just a feature list.
- [ ] Each prioritized item has a value hypothesis or risk to resolve.
- [ ] The initial release is small enough for early feedback yet complete and safe enough for trial scope.
- [ ] User stories have acceptance criteria; Increments have a shared Definition of Done.
- [ ] Testing, integration, delivery, and feedback follow a cadence suited to the context.
- [ ] The team distinguishes deployment, release, and actual value received by users.
- [ ] There is a way to observe users completing goals and to log issues.
- [ ] The backlog is adjusted after feedback; decisions have clear rationale and owners.
- [ ] The team measures quality alongside delivery speed, avoiding trading trust for higher release counts.

When applying the first principle, keep asking: **"What concrete benefit have customers received from running software, what evidence proves it, and how soon can we safely deliver the next useful piece?"** The answers to these three parts should guide how stories are written, backlogs ordered, Scrum/Kanban organized, XP practiced, and workflows improved in subsequent development cycles.
