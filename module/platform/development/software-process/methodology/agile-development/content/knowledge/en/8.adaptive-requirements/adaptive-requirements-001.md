# Evolving Requirements Understanding Through Feedback Loops

In a software project, initial requirements often reflect **what stakeholders understand at the time of discussion**, rather than the full truth about users, business rules, and technical capabilities. Once the product starts being built and used, the team discovers unforeseen situations: users interpret things differently from designers, business policies have exceptions, data is incomplete, or an integration runs slower than expected.

**Adaptive requirements** is an approach that treats requirements understanding as something that can **evolve progressively through evidence**. The team still needs goals, agreements, acceptance criteria, and change control; the difference is that the team proactively validates unknowns, updates decisions, and delivers value incrementally.

This is a core capability in **AGILE_DEVELOPMENT**: adaptive software development through early feedback, incremental product delivery, and continuous improvement. User stories, the Product Backlog, Scrum, Kanban, and XP practices help turn that principle into concrete learning loops.

After this lesson, learners will be able to:

- Distinguish **needs, assumptions, proposed solutions, agreed requirements**, and **evidence**.
- Design feedback loops to clarify areas of uncertainty in requirements.
- Write and refine user stories, business examples, and acceptance criteria based on new understanding.
- Adjust the Product Backlog, delivery scope, and priorities while staying aligned with product goals.
- Determine when to clarify further, when to validate with working software, and when to address risks before release.

## 1. Software Requirements Do Not Emerge Fully Formed Up Front

A statement such as “customers need to schedule home parcel pickup” seems clear, yet contains many open questions:

- Does the customer choose **an exact point in time** or **a time window**?
- Is the time slot confirmed immediately, or must it wait for a dispatcher?
- If no courier is available in the area or volume surges suddenly, how does the system notify the user?
- When the customer edits the address, is the previously selected schedule still valid?
- Do customers want **fast scheduling** or **certainty about when the courier will arrive**?

Writing a very long document before testing with users may help capture many rules, but it does not guarantee that assumptions about needs and usage are right. Conversely, starting to code before understanding rules that affect money, safety, or data consistency can also create major risks.

### Different Layers of Information

| Layer | Core Question | Parcel Pickup Service Example |
| --- | --- | --- |
| **Problem / need** | What is the user trying to achieve and what difficulty do they face? | Not wanting to wait all day without knowing when someone will arrive |
| **Product goal** | What outcome will show that the product creates value? | Senders proactively schedule pickup and receive reliable confirmation |
| **Assumption** | What does the team believe is true without having verified it? | Customers want to choose 30-minute time slots |
| **Option** | How might the problem be solved? | Choose a two-hour window, send estimated arrival time, allow rescheduling |
| **Rule / constraint** | What behavior or condition is mandatory? | Do not confirm beyond the area's pickup capacity |
| **Acceptance criterion** | How do we know the item behaves as expected? | When a time slot is full, the customer cannot receive confirmation for that slot |
| **Evidence** | What observable fact supports or refutes an assumption? | During testing, customers prioritized time commitment over slot granularity |

Separating these layers helps avoid a common mistake: **treating a stakeholder-proposed solution as a verified need**. If operations asks to “add a call-courier button,” the team needs to uncover the underlying problem: customers may lack status visibility rather than lacking a call button.

### Adaptability Does Not Mean Lack of Discipline

Evolving requirements do not mean:

- Failing to record important decisions and exceptions.
- Continuously changing work without assessing impact.
- Ignoring quality, security, or mandatory regulations.
- Letting a single opinion immediately dictate product direction.
- Having no one accountable for the Product Backlog and priorities.

**Principle:** Accept that understanding can change, while maintaining the ability to explain **why** it changed, **based on what evidence**, and **how it affects scope, cost, and risk**.

## 2. Empirical Thinking: From Assumed Certainty to Validated Learning

A team typically encounters three categories of information:

1. **Known and grounded:** For example, an approved business rule, or a documented API whose integration has already been tested.
2. **Known unknowns:** For example, not yet knowing how long users tolerate waiting or whether the system handles two simultaneous bookings for the last slot.
3. **Unknown unknowns:** Situations that only surface when users interact with the system, real data shifts, or the system runs under unusual conditions.

It is impossible to eliminate every uncertainty before starting. The goal is to **bring critical uncertainties to light early**, validate them at reasonable cost, and avoid investing heavily in work that depends on an unreliable assumption.

### Categorizing Unknowns Before Deciding

| Type of Uncertainty | Example | Useful Feedback |
| --- | --- | --- |
| **Value** | Do senders really need to pick an exact time? | Contextual interviews, task observation, behavioral measurement |
| **Usability** | Can users distinguish “request submitted” from “schedule confirmed”? | Testable prototype, usability testing |
| **Business** | Can a pickup be canceled or rescheduled once a courier has accepted the route? | Discussion with policy decision-makers, exception examples |
| **Technical** | Can the system prevent overbooking capacity? | Integration experiments, concurrency testing |
| **Operational** | Is the estimated pickup time reliable during rain or heavy traffic? | Production data, latency observation, dispatch insights |
| **Coordination** | How long do exception decisions take? | Tracking wait times, blocked work, and decision owners |

It is usually best to validate assumptions first that are **both high-impact and low-evidence**, especially when the outcome could change the entire solution. For example, before building a minute-by-minute time picker, the team should investigate whether customers actually need that precision or just want a dependable appointment window.

## 3. How Feedback Loops Change Requirements Understanding

A useful learning loop requires **a clear question**, **an appropriate validation test**, **contextualized evidence**, and **a next decision**.

~~~mermaid
flowchart TD
    A["Understand problem and goal"] --> B["State uncertain assumption"]
    B --> C["Choose a small validation test"]
    C --> D["Build prototype / Increment / experiment"]
    D --> E["Observe and gather evidence"]
    E --> F{"What does the evidence say?"}
    F -->|"Supports"| G["Clarify or expand requirements"]
    F -->|"Refutes"| H["Pivot solution / priority"]
    F -->|"Insufficient"| I["Design next validation"]
    G --> J["Update backlog and decisions"]
    H --> J
    I --> C
    J --> A
~~~

This loop may last a few hours for a logic test, a few days for a prototype, or several weeks for usage outcomes that require periodic observation. **Shortening the feedback loop** means reducing unnecessary waiting time to learn what matters, not forcing every decision from too small a sample.

### Five Steps to Close a Learning Loop

**Step 1 — Write the assumption in a testable form.**

Instead of “we need to make the time picker UI look better,” write:

> We believe parcel senders abandon requests because they do not know whether their chosen time slot is confirmed. If confirmation status is made clear, senders will complete requests with fewer support contacts.

A hypothesis should be tied to a specific user group and situation. It does not need overly formal research phrasing, but the team must know what would change its mind.

**Step 2 — Choose the smallest validation that answers the question.**

If the team needs to know whether users understand the status, a testable prototype is enough for the first loop. If it needs to verify that capacity cannot be overbooked, technical testing and appropriate data are required. Interviews should not be used to “prove” the system is safe under load, nor unit tests to “prove” users find a feature useful.

**Step 3 — Collect feedback.**

When observing, record both outcomes and context: who participated, what task they were given, device, timing, technical errors, or influencing conditions. Qualitative data helps explain **why**, while quantitative metrics reveal **scale and trends**.

**Step 4 — Interpret and decide.**

One user failing to understand the phrase “received” may signal a copy issue; it is not enough to conclude the entire scheduling flow is broken. The team can decide to stay the course, adjust the design, expand the experiment, or drop a hypothesis, along with a confidence level.

**Step 5 — Update what the team will do next.**

Feedback is useful when it updates user stories, acceptance criteria, the Product Backlog, priorities, or the verification plan. A demo full of opinions without follow-up decisions is merely **input**, not a closed learning loop.

## 4. Gathering Feedback from the Right Sources

No single feedback source covers all requirement types. Three layers regularly complement one another:

| Source | What Do You Learn? | How Can It Be Collected? | What Should You Not Conclude from This Source Alone? |
| --- | --- | --- | --- |
| **Users and business** | Needs, rules, experience, friction points | Task observation, interviews, domain expert discussions, prototype testing | That the system will definitely handle load or resist technical failures |
| **Software under development** | Does execution behavior match examples and remain compatible? | Unit tests, integration tests, acceptance tests, code review, CI | That the feature definitely creates value for users |
| **Production and support systems** | What happens in real usage under real data and traffic? | Metrics, logs, traces, support tickets, limited rollouts | That a single incident is the root cause of all user problems |

### Interviews: Explore Real Situations, Not Just Desired Solutions

Asking “Do you want a reschedule button?” often prompts an agreeable yes. Instead ask:

- “When was the last time you wanted to change a pickup schedule?”
- “What did you do then? Which step took the most time?”
- “How did you know rescheduling succeeded?”
- “If you could not reschedule, what was the real-world consequence?”

Questions grounded in past experience uncover problems and constraints better than asking users to design the product themselves. Findings still need validation across different groups and contexts.

### Prototypes: Surface Misunderstandings Before Deep Coding

A prototype lets users try a task such as:

> “You selected the 14:00–16:00 window. Show when you know for sure the courier will arrive and what you can do if you need to reschedule.”

The observer should not guide the user immediately when they get stuck, as that hides real friction. Record where they pause, wording they misinterpret, and goals they fail to complete.

### Testing: Turn Business Decisions into Verifiable Behavior

Once business rules are clarified, developers and testers can turn examples into tests. This exposes differing interpretations right during construction, especially at edge cases such as two customers picking the last available slot simultaneously.

### Limited Rollout: Discover What Was Previously Unseen

After meeting required quality standards, the team can release a capability to an appropriate user segment and observe outcomes, errors, support feedback, and load. This validates assumptions that prototypes or test environments could not answer. Clear criteria for expanding or stopping, plus impact mitigation if issues arise, are required.

## 5. End-to-End Example: “Schedule Home Parcel Pickup”

This is a **hypothetical scenario for learning purposes**, with illustrative rules and numbers. Do not treat these rules as the policy of any specific business.

### 5.1. Initial Input: A Seemingly Clear Proposal

A stakeholder says:

> “Customers must be able to pick the exact time the courier arrives to collect the parcel. Build a 15-minute time picker.”

If the team codes right away, they may spend significant effort building a time picker, integrating courier calendars, and handling slot reservations. First, ask: **Why do customers need 15-minute precision?**

The product lead reviews several support cases. Customers say they often have to wait half a day without knowing whether their request was confirmed. This is initial evidence of a **different need**: predictability and trust, not necessarily 15-minute precision.

The team records:

| Item | Notes After Initial Discussion |
| --- | --- |
| Problem | Senders do not know the arrival time window or confirmation status |
| Assumption A | A reliable two-hour window may be better than an exact time that is often late |
| Assumption B | Separating “request submitted” and “schedule confirmed” will reduce confusion |
| Major risk | Confirming beyond pickup capacity breaks both schedules and user expectations |
| Unknowns | Reservation capability, reschedule/cancel policy, confirmation SLA, area capacity data |

### 5.2. First Feedback Loop: Validating the Problem and Experience

The team builds a prototype containing:

- A list of **requestable time windows**.
- A **“Pending confirmation”** status after submission.
- A **“Confirmed: 14:00–16:00”** status once validly confirmed.
- Clear guidance if the schedule cannot yet be confirmed.

Users try the scheduling task. The team observes that some users think the “Submit request” button means the schedule is already guaranteed; others want to know how rescheduling affects courier arrival time.

**New learning:** Statuses must be clearly distinguished and the level of commitment explained. The team revises the wording and prioritizes clarifying **confirmation rules** rather than simply adding finer time options.

Do not assume all users behave like the test group. If the sample is small or consists only of tech-savvy users, the team must document that limitation and continue observing appropriate segments.

### 5.3. Second Feedback Loop: Clarifying Business and Technical Rules

The dispatcher explains that an area has **finite capacity per time window**. To create concrete verification checks, the team agrees on illustrative rules:

1. A time slot in Area A accepts at most **3 confirmed orders**.
2. Once 3 orders are reached, subsequent customers cannot receive confirmation for that slot.
3. “Request submitted” is **different from** “Confirmed”; confirmation is shown only after the system reserves processing capacity.
4. If two requests arrive simultaneously when only one spot remains, at most **one request** is confirmed.
5. When an error occurs, the customer sees an appropriate status and can retry as guided, rather than falsely appearing scheduled.

These are illustrative rules **decided together with the business**. Questions such as reservation expiration, address changes, cancellation after route assignment, and stale data must be flagged for clarification; developers should not silently pick policies on their own.

The team creates an integration test for two concurrent requests. If the mechanism simply reads “slot available” and writes independently, both could be confirmed, exceeding capacity. Technical feedback leads to an added requirement on **confirmation consistency**, which also affects UI messaging.

### 5.4. Third Feedback Loop: Validating in Operations

Once the Increment meets the Definition of Done, the team enables the feature for a monitored pilot area. They observe:

- Rate of validly confirmed requests.
- Rate of users accurately recognizing request status.
- Time from submitting a request to receiving a result.
- Number of failed confirmation requests and their causes.
- Number of support contacts about unclear schedules per related requests.

Suppose data shows many requests are confirmed properly, yet pickups frequently run late during peak hours. **The new learning is no longer primarily about the UI**, but about dispatch capacity and time-window reliability. The Product Owner and operations team can prioritize adjusting capacity allocation or scheduling promises before adding finer-grained time selection.

### 5.5. Why Did the Chain of Requirements Change?

| Stage | Understanding / Requirement | Source of Evidence | Decision |
| --- | --- | --- | --- |
| Initial | “Let customers pick 15-minute slots” | Stakeholder proposal | Validate the underlying need |
| After interviews & prototype | Customers need reliable windows and clear status | Task observation and user feedback | Prioritize windows and confirmation |
| After technical testing | Must prevent overbooking under concurrent requests | Integration tests, risk analysis | Add consistency rules and acceptance criteria |
| After limited rollout | Peak-hour pickup delays erode trust | Operational and support data | Adjust capacity allocation rules and scheduling promises |

The team is not necessarily “changing goals constantly.” **The value goal remains enabling senders to schedule proactively and trust the schedule**, while understanding of how to achieve it becomes more accurate with each loop.

## 6. From Feedback to Deliverable User Stories

In Agile, a user story can serve as a **conversation anchor about value**. A common template is:

> As a **[role]**, I want **[capability]**, so that **[value or goal]**.

For the parcel pickup example:

> As a parcel sender, I want to know whether my pickup request is **pending or confirmed for a specific time window**, so that I can plan my schedule and avoid submitting duplicate requests.

This user story is more meaningful than “Create status API,” because it identifies **who benefits** and **what becomes possible**. Even so, the story alone is not enough to implement safely. Rules and acceptance examples still need discussion.

### 6.1. The Three Cs: Card, Conversation, Confirmation

A common model for understanding user stories is:

- **Card:** A concise description of the need, enough to serve as a reminder and support prioritization.
- **Conversation:** Ongoing discussions to uncover rules, scenarios, and trade-offs.
- **Confirmation:** Examples or acceptance criteria that confirm shared understanding.

A user story is not a contract completed simply by filling out a template. When new evidence changes understanding, the team updates both the **decisions reached through conversation** and the **verification examples**.

### 6.2. Writing Acceptance Criteria as Observable Behavior

An illustrative set of acceptance criteria for the story above:

1. After submitting a valid request before confirmation arrives, the user sees **“Pending confirmation”**, not a message guaranteeing a schedule.
2. When the system confirms available capacity, the user sees the **time window, date, area, and request ID**.
3. If confirmation is not possible because the slot is full, the user receives an understandable reason and can select another available window.
4. For two concurrent requests competing for the last spot, the system does not confirm both when only one spot remains.
5. If status lookup temporarily fails, the UI does not default to showing “Confirmed”; it informs the user how to check again.

Constraints related to personal data, security, and accessibility must also be agreed upon for the real context. Acceptance criteria typically apply to **a single item**, whereas the **Definition of Done** is a formal description of the quality standards an Increment must meet to be considered complete. The two concepts complement each other.

### 6.3. Given–When–Then Examples Expose Disagreements

~~~gherkin
Feature: Parcel pickup slot confirmation

  Scenario: Request confirmed when capacity is available
    Given the 14:00-16:00 slot in Area A has 1 spot remaining
    And the sender provides a valid address in Area A
    When the sender requests that slot
    And the system successfully reserves capacity per business rules
    Then the request displays status "Confirmed"
    And confirmation details show the date, time window, and request ID

  Scenario: Time slot is full
    Given the 14:00-16:00 slot in Area A has no spots remaining
    When the sender requests that slot
    Then the system does not confirm a schedule for that slot
    And the sender is guided to choose another time window

  Scenario: Confirmation result not yet available
    Given a submitted request with no reservation result yet
    When the sender opens the tracking page
    Then the system displays status "Pending confirmation"
    And does not display a confirmed schedule
~~~

The testing team needs to add cases for **two concurrent competing requests**, delayed or duplicate confirmation messages, and retries after network interruptions. Some scenarios depend on actual transaction design and integration, so Gherkin lines alone do not prove the system guarantees consistency.

### 6.4. Which Questions Do Not Need Immediate Lock-In?

The team may not need to build rescheduling in the first slice, yet must still capture dependencies or constraints with direct impact. For example, if the system does not yet support rescheduling, the UI must state that limitation clearly; it must never give the impression the capability exists.

**Just-enough clarification** means understanding enough to build a slice of value that is **safe and verifiable**, while leaving room for what must be learned in the next loop. It is not an excuse to skip edge cases that could corrupt data, violate policy, or expose users to risk.

## 7. Refinement: Adjusting the Product Backlog with What Was Learned

**Product Backlog refinement** is the ongoing activity of breaking down and clarifying Product Backlog Items. The team can add descriptions, ordering, sizing, and needed details as items approach implementation.

In **Scrum**, the Product Backlog is an emergent, ordered list of what is needed to improve the product. **The Product Owner is accountable for effective Product Backlog management**; Developers and people with relevant knowledge collaborate to clarify items. The Product Backlog is not a plan frozen at the start of the project.

### 7.1. From a Big Idea to Feedback-Ready Slices

Initial idea:

> “Build a full home parcel pickup system with time selection, rescheduling, notifications, routing, and reporting.”

This scope is too broad to validate an assumption quickly. The team can choose **vertical slices**:

| Slice | Capability Achieved by User or System | What Can Be Learned |
| --- | --- | --- |
| 1 | Senders view requestable appointment windows in a pilot area | Do users understand the options and have a need for them? |
| 2 | Senders submit a request and see clear processing status | Can they distinguish a submitted request from a confirmed schedule? |
| 3 | System confirms when capacity exists and prevents overbooking | Are the rules and integration mechanism reliable enough? |
| 4 | Senders receive notifications when status changes | Do notifications reduce support inquiries? |
| 5 | Senders reschedule under agreed conditions | Which high-impact exceptions need handling? |

This is a **suggested split**, not a universally fixed sequence. Depending on risks and existing systems, confirmation and capacity control might need to accompany the first slice to ensure no harm is caused. When necessary, the team runs technical verification in a safe environment before allowing real bookings.

A **vertical slice** should produce meaningful end-to-end behavior. Splitting into “finish database, finish backend, finish frontend” may be convenient for task assignment, but each technical layer alone rarely answers questions about user value.

### 7.2. Using INVEST as Story Quality Questions

A common way to evaluate user stories is **INVEST**:

| Letter | Meaning | Question During Requirements Clarification |
| --- | --- | --- |
| **I – Independent** | Relatively independent | Can dependencies be reduced or value delivery split out? |
| **N – Negotiable** | Open to negotiation | Does the team still have room to discuss solution and scope? |
| **V – Valuable** | Creates value | Who benefits and why is this worth doing? |
| **E – Estimable** | Estimable | What uncertainty still prevents forecasting size? |
| **S – Small** | Small enough | Can it be completed and verified within an appropriate working cycle? |
| **T – Testable** | Verifiable | Do we know what proves the expected behavior is met? |

INVEST is a **thinking guide**, not an absolute rule every Product Backlog Item must strictly satisfy. Infrastructure risk reduction or technical investigation does not always fit a user story template, yet can still be vital for the Product Goal.

### 7.3. Prioritizing by Value, Risk, and Learning Potential

When feedback generates a new request, do not default to putting it at the top of the backlog. Evaluate:

- **Goal alignment:** Does the new item help solve the user problem and advance toward the Product Goal?
- **Impact and urgency:** If left unaddressed, what consequences do users or the system face?
- **Confidence level:** Is this an observed fact or just an opinion / assumption?
- **Opportunity cost:** Choosing it means delaying what else?
- **Uncertainty:** Can a cheaper validation test be run before making a large commitment?
- **Dependencies:** Are there technical, business, or operational risks to resolve first?

**Feedback does not automatically become a mandatory requirement.** Feedback is input; the person accountable for the product must review it, order the backlog, and explain trade-offs.

## 8. Rules Discovered Gradually: How to Record Without Losing Knowledge

The danger is holding rich discussions while decisions remain buried in private chats or one person's memory. Documentation should be **lightweight enough to update frequently** and **clear enough to re-verify**.

### 8.1. Assumption and Evidence Log

A short record can include:

| Field | Example |
| --- | --- |
| ID or title | ASSUMPTION-07 – Time slot precision |
| Question | Do customers really need 15-minute slots? |
| Current assumption | A reliable two-hour window is more useful than an exact time that is prone to delays |
| Validation method | Contextual interviews on recent situations, testing two displays on a prototype |
| Evidence | Most test participants prioritized knowing the schedule is confirmed; further validation needed with specific customer segments |
| Confidence level | Preliminary, small sample not yet representative of all areas |
| Decision | Build the two-hour window slice for pilot; continue monitoring demand for exact appointments |
| Owner / review timing | Product Owner and research team once pilot data arrives |

Not every question needs to become a lengthy document. What is worth keeping is **assumption, evidence, decision, limitations, and next step**.

### 8.2. Business Decisions and Change Trail

A short template:

~~~text
Problem:
  Two customers pick the last available spot in the same time window.

Agreed rule:
  Do not confirm beyond area capacity.

Applicable conditions:
  Area A, time windows managed by the dispatch system.

Example:
  Only 1 spot left; 2 concurrent requests -> at most 1 confirmation.

Decision maker:
  Owner of parcel pickup dispatch policy.

Follow-up actions:
  Update acceptance criteria and integration tests;
  define the experience for unconfirmed requests.
~~~

When rules change, capture the **reason and effective date** if important for operations, auditing, or support. Decisions affecting access rights, money, personal data, and policy may require formal organizational approval; Agile does not eliminate those responsibilities.

### 8.3. Acceptance Criteria Must Reflect What Was Agreed

If the team switches from “confirm immediately on button click” to “confirm after reserving capacity,” update not only the UI but also:

1. Related user stories and acceptance criteria.
2. Test examples, including rejections and concurrency handling.
3. Telemetry events, so “request submitted” is not confused with “successful booking.”
4. User notifications and support documentation.
5. Integrations that depend on confirmation status.

**Consistency across requirements, tests, and observable behavior** prevents situations where docs are updated while code runs old rules, or code changes while analytics remain unadjusted.

## 9. Collaboration: Who Evolves Requirements Understanding Together?

Adaptive requirements are not solely the responsibility of a Business Analyst or Product Owner. Each perspective brings essential input into the learning loop:

| Role / Perspective | Key Contribution |
| --- | --- |
| Users / customers | Real usage situations, behaviors, friction, feedback on value |
| Stakeholders and domain experts | Rules, policies, constraints, organizational goals |
| Product Owner | Creating clarity on goals and Product Backlog order; weighing value, risk, and opportunity |
| Developers | Technical options, system limits, slicing strategies, verification design |
| Testers | Examples, edge cases, risks, and evidence of acceptable behavior |
| UX designers | How users understand the interface and interaction flow |
| Operations / support | Production errors, infrastructure dependencies, customer feedback, resilience |

In Scrum, **the Product Owner is one person accountable for the Product Backlog**, but that accountability does not mean the Product Owner must personally know every business rule or design every solution. The team needs clear pathways for information from the right experts to reach the right decision makers.

### Communicate Early, Record Decisions Concisely

Example of an effective question from Developers:

> “In the schedule confirmation story, when an area has only one spot left and two requests arrive concurrently, does the business want at most one confirmation or a waitlist? Without a decision, implementing confirmation is blocked. The team proposes enforcing strict capacity and returning an unconfirmed status for the second request.”

This question provides context, a concrete case, options, and impact. A business owner can decide much faster than with a contextless “how do we handle full slots?”

The team should agree on **points of contact, reasonable response times, and how decisions are recorded**. Large meetings are not needed for every question, nor should blocking issues wait until the end of the Sprint.

## 10. How Scrum, Kanban, and XP Support Adaptive Requirements

### 10.1. Scrum: Inspecting and Adapting the Product Backlog

In Scrum, the three pillars of empiricism are **transparency, inspection, and adaptation**. Evolving requirements understanding appears at multiple points:

- **Product Backlog refinement:** Continuously clarifying and breaking down Product Backlog Items based on new knowledge, rather than only in one mandatory fixed-day meeting.
- **Sprint Planning:** The Scrum Team agrees on a **Sprint Goal**, selects work, and builds a plan based on current priorities and information.
- **During the Sprint:** Developers can discuss and negotiate Sprint Backlog scope with the Product Owner as understanding evolves, without jeopardizing the Sprint Goal.
- **Daily Scrum:** Developers inspect progress toward the Sprint Goal and adapt their plan; this is not a review session for every new requirement.
- **Sprint Review:** The Scrum Team and stakeholders inspect the product alongside changing context, discuss learnings, and adapt the Product Backlog as needed.
- **Sprint Retrospective:** The team inspects collaboration and process so future learning loops become more effective.

**Important distinction:** The Sprint Goal provides focus and relative stability within a Sprint. Discovering a new requirement does not mean every proposal must enter the current Sprint. The Product Owner and Developers must evaluate impact, ability to protect the Sprint Goal, and the right time to act.

### 10.2. Kanban: Making Blocked Requirements and Clarification Flow Visible

In a continuous flow of incoming requirements, a team can use Kanban:

~~~text
Ideas / Feedback
       ↓
Problem validation needed → Rule clarification needed → Ready → In Progress
                                                                   ↓
                                                        Test / Observe Results
                                                                   ↓
                                                          Deliver / Learn
~~~

Explicit policies clarify:

- When does a requirement have enough information to be pulled into work?
- Who answers questions when rules are missing?
- How are blocked items flagged and resolved?
- When should an item return to discovery?
- At which workflow states does the team limit **WIP (work in progress)**?

Tracking how long items wait for clarification helps uncover bottlenecks. However, **cutting wait time by guessing requirements** is not a reliable improvement. Wait time should be reduced through better access to information and decision makers.

### 10.3. XP: Validating New Understanding Close to Coding

**Extreme Programming (XP)** practices can shorten technical feedback loops:

- **TDD (Test-Driven Development):** Express behavior via tests, make tests pass, and improve code while preserving behavior.
- **Acceptance tests from examples:** Domain experts, Developers, and testers align on expected scenarios together.
- **Pair programming:** Get immediate feedback on design and implementation while coding.
- **Continuous integration:** Check small changes frequently and catch integration issues early.
- **Refactoring:** Improve internal design under test protection, making the system easier to adapt to new understanding.

XP does not replace discovering user value. Tests can prove that agreed rules are implemented within test scope; **real users and production data** still need to confirm whether those rules create value.

## 11. Measuring Whether Requirements Feedback Loops Work

Requirements discovery quality should not be judged solely by **document page counts**, **questions answered**, or **stories created**. Those numbers do not show whether understanding is moving in the right direction.

| Metric / Signal | What Does It Reveal? | Misinterpretation to Avoid |
| --- | --- | --- |
| **Time to feedback** | Time from testing an assumption to receiving a usable signal | Fast does not automatically mean reliable |
| **Time to decision** | Time from raising a decision question to stakeholders agreeing on direction | Deciding quickly without proper authority or expertise can cause rework |
| **Blocked time due to unclear requirements** | Where waiting is slowing workflow | Do not blame individuals when collaboration policies are flawed |
| **Rework due to differing interpretations** | Waste caused by inconsistent rule interpretation | Do not treat every learning-driven change as failure |
| **Cycle time / lead time** | How long work takes through the flow per team-defined boundaries | Shrinking it by skipping testing increases risk |
| **Key assumptions validated** | Which uncertainties the team is reducing | Do not chase meaningless small tests for volume |
| **User outcome** | Did the change improve task completion and value? | Do not draw firm conclusions from a few isolated results |
| **Quality guardrails** | Does value come with bugs, incidents, or other harm? | Do not ignore them when headline business metrics rise |

### Waiting Time Example

Suppose a story requires:

| Activity | Illustrative Time |
| --- | ---: |
| Clarifying rules affecting confirmation logic | 3 days waiting |
| Development and testing | 2 days |
| Waiting for business example sign-off | 2 days |
| Deployment and initial feedback | 1 day |
| **Sequential total** | **8 days** |

If the team has a business point of contact for timely short discussions and shared acceptance test examples, the two clarification waits can drop significantly **without cutting testing**. These are illustrative hypothetical numbers; real measurement must distinguish business days, calendar days, parallel work, and post-deployment observation time.

### Observing Trends Rather Than Single Data Points

One conflicting piece of feedback does not prove the product is wrong; one green test suite does not prove the need is right. Look at **multiple evidence sources**, track trends, and record measurement conditions. Especially for behavioral experiments, consider user segments, sample size, and observation duration before making major investments.

## 12. Anti-Patterns That Break Requirements Evolution

| Anti-Pattern | Consequence | Corrective Action |
| --- | --- | --- |
| “Requirements are signed off, no further questions allowed” | Misunderstandings persist until final acceptance | Keep clarification open and record change decisions responsibly |
| “We’re Agile so we don’t need any documentation” | Rules and decisions vanish when team members change | Capture concise assumptions, examples, decisions, and acceptance criteria |
| Every user suggestion becomes a high-priority backlog item | Product goals get diluted and shift constantly | Separate raw input from prioritization decisions |
| Asking users what button they want instead of their real problem | Easy to build requested solutions that deliver no value | Ask about recent situations, goals, and current workarounds |
| Splitting work purely by technical layer | Long integration waits before any value is visible | Slice thinly with end-to-end verifiable behavior |
| Writing criteria only for the happy path | Exceptions trigger bugs, disputes, and rework | Include boundary, invalid data, concurrency, and dependency failure examples |
| Waiting until end of Sprint to clarify blocking requirements | High wait times despite regular meetings | Establish early contacts and answer channels |
| Changing Sprint scope after every new opinion | Loss of focus and missed Sprint Goals | Assess impact, negotiate with Product Owner, prioritize backlog |
| Drawing firm conclusions from tiny survey samples | Decisions built on unrepresentative signals | Note limitations and continue validating with right segments |
| Changing rules without updating tests and support docs | System exhibits conflicting interpretations | Sync stories, acceptance criteria, tests, and user messaging |
| Rushing release with unresolved critical risks | Corrupted data or broken user trust | Uphold Definition of Done and safe release criteria |

## 13. Practice Exercise: Clarifying Requirements Through Three Feedback Loops

**Context:** An online learning platform receives a request to “add a learner reminder feature because many learners have not completed their first lesson.” The team does not yet know why learners fail to start, which channel helps, or whether progress-saving bugs are forcing learners to repeat work.

### Task 1 — Separate Problem, Assumptions, and Solution

Fill in the table:

| Information Type | Proposed Answer |
| --- | --- |
| Observed problem | Many registrants have not completed the first lesson |
| Assumption A | Learners forget to return after registering |
| Assumption B | Learners cannot find the right starting lesson |
| Assumption C | Progress saves inaccurately, causing them to lose motivation |
| Initially proposed solution | Send learning reminder notifications |
| Outcome to validate | More learners actually start and complete the first lesson without increased annoyance feedback from notifications |

**Question:** If the team immediately builds only reminder notifications, which assumption is it implicitly treating as true? How could that assumption be tested at lower cost?

### Task 2 — Design Three Feedback Loops

| Loop | Question | Suggested Validation | Decision That Could Change |
| --- | --- | --- | --- |
| 1 – Users | Why haven’t learners started? | Contextual interviews and observing new learners finding the first lesson | Prioritize lesson discovery, content, or reminders |
| 2 – Software | Is completion progress saved and displayed accurately? | Test progress-saving logic under network drops, page reloads, and multiple devices | Fix bugs before investing further in reminders |
| 3 – Real usage | Does a small change improve first-lesson completion? | Limited rollout observing completion rate under a consistent definition | Expand, adjust, or stop the solution |

For each loop, write the **assumption, evidence source, review timing, limitations, and next action**. If Loop 1 shows many users do not know which lesson to pick, the team can test **suggesting a starting lesson** before sending more notifications.

### Task 3 — Write a User Story and Three Acceptance Criteria

Example:

> As a new learner, I want to know the right lesson to start with and see my saved progress, so that I can continue learning without searching from scratch.

Criteria may include:

1. When a learner opens the page after registering, the system displays a clear link to the selected lesson per agreed rules.
2. Upon completing a lesson, progress is saved and displayed consistently after page reload.
3. When saving progress fails, the UI does not falsely report success and guides how to retry.

Identify **which rules are still missing** (e.g., how “right lesson” is determined, what “completed” means), **who needs to decide**, and **which tests could expose defects**.

### Task 4 — Re-Prioritize the Backlog with New Evidence

Suppose the loop results are:

- Several learners say they do not need reminders; they quit because the opening lesson is too long.
- Testing reveals progress is not saved when the network drops mid-lesson.
- Pilot data is not yet large enough to conclude the impact of reminder notifications.

Choose an order of execution with justification. A reasonable approach is to **assess the impact of the progress-loss bug and fix essential data risks**, continue validating lesson chunking and onboarding flow, and revisit reminders once clearer evidence arrives. Final ordering depends on severity, number of affected users, and product goals; the lesson does not assume a single always-correct sequence.

## 14. Short Working Template for an Agile Team

Before pulling an important item into work, a team can ask:

- [ ] **Value:** Who faces what problem? What improves if solved?
- [ ] **Evidence:** What is known for sure, and what remains an assumption?
- [ ] **Risk:** Are there rules or limits affecting quality, safety, security, money, or data?
- [ ] **Slice:** What is the smallest usable, verifiable piece?
- [ ] **Collaboration:** Who holds the information and decision authority for exceptions?
- [ ] **Acceptance criteria:** Are there examples for the main flow, boundaries, and critical errors?
- [ ] **Definition of Done:** Which quality standards will the deliverable meet?
- [ ] **Feedback:** Who will test, what will be observed, and when?
- [ ] **Adaptation:** How will new evidence drive decisions and backlog updates?

This checklist does not have to be filled out as a long form for every minor bug. It is a reminder for the team to **ask the right questions at the right time**, especially for high-impact items with little evidence.

## 15. Self-Check Questions

1. Why can a very detailed requirements document still miss real user needs?
2. What is the difference between a *need*, *proposed solution*, *assumption*, and *acceptance criterion*?
3. In the parcel pickup example, what feedback shifted the team's focus from “exact time picking” to “reliable confirmation”?
4. Can a user interview confirm that an overbooking prevention mechanism is technically sound? What should be used to verify it?
5. What role do the Three Cs of a user story play as requirements understanding changes?
6. Why do acceptance criteria not replace the Definition of Done?
7. How does Product Backlog refinement support progressive understanding of requirements?
8. When a stakeholder brings new feedback mid-Sprint, must the team put it directly into the Sprint Backlog?
9. If clarifying business rules takes three days of waiting and coding takes one day, where should the team inspect the bottleneck?
10. What signs show a team is **learning valuable new insights**, rather than merely creating more stories and meetings?

**Key takeaway:** Adaptive requirements do not start by rejecting plans or documentation. They start by acknowledging that **understanding of both problem and solution can always improve**. In Agile, teams continuously clarify assumptions, deliver verifiable slices, gather feedback from users, software, and operations, and update user stories, acceptance criteria, and the Product Backlog. **Every feedback loop should help the team make better decisions**, while maintaining quality and staying focused on product value.
