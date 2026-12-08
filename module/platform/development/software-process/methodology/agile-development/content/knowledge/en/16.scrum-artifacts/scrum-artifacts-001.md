# Product Backlog and the Product Goal Commitment

## 1. Why Does Scrum Need Both Product Backlog and Product Goal?

In a software product, ideas and requests usually exceed the Scrum Team's capacity: new features, bugs, experience improvements, security controls, integration changes, technical debt, and questions that need exploration. If you only keep a list of tasks and work through them one by one based on who submitted the request, the team may stay very busy without knowing whether the product is moving closer to the desired value.

Scrum solves that problem with a linked pair of concepts:

- **Product Backlog** is the artifact containing the **emergent, ordered list** of what is needed to improve the product. It is the **single source of work** undertaken by the Scrum Team for the product.
- **Product Goal** is the **commitment of the Product Backlog**: it describes a future state of the product that the Scrum Team works toward. It provides a shared target for the team to plan against and inspect progress.

The Product Backlog answers **"what might we need to do, and in what order?"**; the Product Goal answers **"why do those choices together lead toward a valuable product state?"**.

For example, an online learning platform receives dozens of suggestions: adding course filters, fixing duplicate enrollment bugs, integrating payments, building analytics dashboards, sending SMS messages, and improving access permissions. If the current Product Goal is to **enable learners to reliably self-enroll in free courses**, the team evaluates items by how much they contribute to that goal, rather than assuming every request must be built immediately.

This is a core part of **AGILE_DEVELOPMENT**: using goals and a backlog to adapt to early feedback, deliver valuable Increments, foster collaboration between users and Developers, and improve ways of working through inspect-and-adapt cycles.

> **Key takeaway:** The backlog is a decision-making and communication tool about the product, not a storage bin of promises to fulfill every request. The Product Goal gives backlog ordering a clear purpose.

## 2. What Artifact Is the Product Backlog in Scrum?

### 2.1. Definition According to the 2020 Scrum Guide

The **Product Backlog** is an **emergent**, **ordered** list of what is needed to improve the product. It is the **single source of work undertaken by the Scrum Team**. "Emergent" means that the contents and level of understanding of items change as the team learns more from users, technology, the market, or the running product.

This list does not require all requirements to be known upfront, nor does it require every item to be specified in full detail from day one. Items closer to execution are usually clearer and smaller than distant ideas.

A **Product Backlog Item (PBI)** can be:

| Need Type | Example | Value or Problem to Solve |
| --- | --- | --- |
| **Product capability** | Learners self-enroll in free courses. | Reduce manual handling and enable learner self-service. |
| **Experience improvement** | Clarify failed enrollment statuses. | Reduce confusion and support requests. |
| **Bug / defect** | Fix duplicate enrollment creation. | Protect data integrity and user trust. |
| **Security requirement** | Prevent learners from viewing others' enrollments. | Protect privacy and enforce access control. |
| **Technical improvement** | Add contract tests for the course data service. | Reduce integration failure risk and future rework time. |
| **Discovery / learning** | Test whether learners understand confirmation messages. | Validate assumptions before investing in major features. |
| **Operational obligation** | Upgrade end-of-support components before the deadline. | Reduce disruption risk or violations of applicable regulations. |

There is no rule that the Product Backlog may contain only UI-facing user stories or only business requests. However, items should be evaluated in the **context of improving the product and the Product Goal**, not merely because someone wants the team to "have work to do."

### 2.2. "One Source of Work" Does Not Mean Using Only One Tool

A Scrum Team can store the Product Backlog in a work management system and link it to research documents, customer feedback, source code, or test results. What matters is that stakeholders have **one consistent source of reference for product work and its order**.

If multiple Scrum Teams work on the same product, the Scrum Guide states that they use **one Product Backlog for that product**. Splitting separate views or boards per team can be useful operationally, but it must not turn into conflicting product priorities without a single accountable point.

Conversely, an organization with multiple distinct products must clearly define product boundaries before deciding how many Product Backlogs to maintain.

### 2.3. How Is a Product Bounded?

According to the Scrum Guide, a **product** is a vehicle to deliver value, with a **clear boundary**, known stakeholders, and defined users or customers; a product can be a service, a physical object, or something more abstract.

For an online learning platform, the team needs to agree on:

- Does the product include only the **course enrollment flow**, or the entire find–enroll–track-learning journey?
- Who are the users, customers, stakeholders, and administrators?
- Do payment, identity, and classroom management systems fall inside the product scope or act as external dependent systems?
- What outcomes demonstrate that the product is delivering value?

If the boundary is too broad, goals become unfocused; if the boundary is too narrow around a single technical layer, the backlog easily turns into a list of technical tasks disconnected from user value.

## 3. Product Goal: The Commitment of the Product Backlog

### 3.1. The Product Goal Describes a Future State

The **Product Goal** describes a **future state of the product** that can serve as a target for the Scrum Team to plan against. It resides in the **Product Backlog**, and the rest of the Product Backlog emerges to define what will fulfill that state.

According to the 2020 Scrum Guide, the Product Goal is the **long-term objective for the Scrum Team**. The Scrum Team must **fulfill or abandon one objective** before taking on the next. Abandoning a goal can be the right decision when feedback proves the need has changed; what matters is **making the target change transparent**, rather than letting multiple unrelated goals silently compete.

The Product Goal is not:

- A complete list of all features to be developed.
- A commitment that every Product Backlog Item will be completed.
- A deadline imposed by Scrum on every team.
- A Sprint Goal stretched across several months.
- A slogan so broad that progress cannot be recognized.

### 3.2. Distinguishing Product Vision, Product Goal, and Sprint Goal

| Guidance Level | Question | Example |
| --- | --- | --- |
| **Product vision** | What broad problem does the product exist to solve, and for whom? | Learners can access and manage their course participation conveniently and reliably. |
| **Product Goal** | What next future state of the product is worth pursuing over the longer term? | Eligible learners can find and self-enroll in free courses on the web without staff handling routine cases. |
| **Sprint Goal** | What specific result does this near-term Sprint produce or move closer to? | Pilot learners can enroll in an available free course and see an accurate confirmation. |
| **Increment** | What product capability has actually been completed? | Integrated enrollment flow with access protection, data testing, and compliance with the Definition of Done. |

**Product Vision** is a useful product management tool, but it is not one of the three commitments in the Scrum Guide. **Product Goal, Sprint Goal, and Definition of Done** are the three commitments tied respectively to **Product Backlog, Sprint Backlog, and Increment**.

### 3.3. What Characteristics Make a Product Goal Useful?

A Product Goal should:

1. **Focus on product value or capability**, not merely describe a software-building project.
2. **State the target users/audience and scope clearly**, so the team does not have to guess which "product" is being discussed.
3. **Express a future state concrete enough** to inspect progress and know when it is achieved or should change.
4. **Provide focus** for ordering the Product Backlog without locking down every technical solution.
5. **Be ambitious enough for a timeframe longer than a Sprint**, yet still reachable through Increments.
6. **Be communicated and shared in understanding** by the Scrum Team and relevant stakeholders.

Comparison examples:

| Phrasing | Assessment |
| --- | --- |
| "Build 25 APIs and 12 UI pages." | A list of technical outputs; does not state a user-achievable state. |
| "Become the best education platform." | Too broad; hard to define evidence of completion. |
| "Eligible learners can self-enroll in free courses on the web without manual handling in routine cases." | States the users, future capability, and initial boundary relatively clearly. |
| "Increase the learner enrollment completion rate from the measured baseline to the discussed target level this quarter." | Can be a useful outcome goal if baseline data, measurement methods, and dependency conditions are clear. |

Scrum **does not mandate that every Product Goal follow SMART or OKR formulas**. Those formats can support discussion, but they do not replace a sound understanding of product value and boundaries.

### 3.4. Distinguishing What the Team Delivers from Outcomes to Validate

A value-oriented Product Goal may include a hypothesis that the product will improve user behavior. It is important to distinguish:

- **Product capability within the team's control:** building an Increment that meets the DoD and can be safely used by intended users.
- **Usage outcomes:** enrollment completion rate, support duration, satisfaction; these are also influenced by seasonality, course content, traffic, and factors outside the product.

If baseline metrics are not yet available, the team can start with a goal about the **product capability state**, paired with measurement hypotheses. Avoid promising to "increase conversion by 50%" before knowing the current rate or how to verify it.

## 4. Who Is Accountable for the Product Goal and Product Backlog?

### 4.1. The Product Owner Has Clear Accountability

According to the 2020 Scrum Guide, the **Product Owner** is accountable for maximizing the value of the product resulting from the work of the Scrum Team. The Product Owner is also accountable for effective Product Backlog management, including:

1. **Developing and explicitly communicating the Product Goal.**
2. **Creating and clearly communicating Product Backlog Items.**
3. **Ordering Product Backlog Items.**
4. **Ensuring that the Product Backlog is transparent, visible, and understood.**

The Product Owner may **delegate these activities to others**, yet **remains accountable**. The Product Owner is **one person, not a committee**; the organization must respect their decisions on the Product Backlog for the role to be effective.

### 4.2. How Do Developers and the Scrum Master Contribute?

| Work Question | Product Owner | Developers | Scrum Master |
| --- | --- | --- | --- |
| **What state is the product aiming for?** | Accountable for developing/communicating the Product Goal. | Contribute feasibility evidence, risks, and product insight. | Support goal-setting practices, collaboration, and shared understanding. |
| **What should be done first?** | Accountable for Product Backlog order. | Provide insight into size, dependencies, technical factors, and slicing options. | Help the Scrum Team and stakeholders understand decisions and interact effectively. |
| **How are PBIs sized?** | May influence through trade-offs and clarification. | **Accountable for sizing** the PBIs to be worked on. | Facilitate collaboration techniques when needed. |
| **Which items will the Sprint work on?** | Discuss goals and Product Backlog order. | Select feasible items and plan the Sprint in Sprint Planning. | Ensure Scrum and its events take place effectively. |
| **Is a PBI Done?** | Provide understanding of expected behavior/results. | Create the Increment and adhere to the Definition of Done. | Help the team maintain transparency and effectiveness. |

Users, customers, domain experts, security specialists, or dependent teams are **important sources of information**, but the Product Backlog should not become a place where every stakeholder can directly impose their own ordering.

### 4.3. The Product Owner Is Not a Scribe Recording Every Request

An effective Product Owner **actively selects, declines, defers, splits, and reorders items** as new evidence arrives. They need to understand user needs and business context while listening to Developers about technical constraints, technical debt, and risks.

Conversely, a Product Owner should not simply receive a fixed list of requests from leadership and pass it unchanged to Developers. Without authority to determine order or access to stakeholders, backlog management accountability easily becomes ceremonial.

## 5. What Information Does a Good Product Backlog Item Need?

### 5.1. No Mandatory PBI Template

The Scrum Guide does not require PBIs to be **user stories**, **epics**, **features**, or any specific ticket format. Those representations are optional tools a team may choose. What matters is enough transparency to discuss value, size, dependencies, risks, and the ability to complete them.

A PBI should typically answer:

- **What need/condition** needs improvement and **who** benefits?
- **What outcome or behavior** will change?
- **Why is it worth doing now** compared to other items?
- **What are the size and uncertainty**, and can it be split?
- **What important dependencies, constraints, and failure cases** need clarification?
- **What acceptance criteria or evidence** indicate the desired behavior is achieved?

Distant PBIs may not yet need every answer. As Sprint Planning approaches, the level of detail should be sufficient for Developers to forecast completion and build an Increment meeting the DoD.

### 5.2. Reference Structure of a PBI

| Reference Field | Example | Why It Is Useful |
| --- | --- | --- |
| **Short title** | Learner enrolls in an available free course | Makes the problem/capability recognizable. |
| **Value context** | Learners currently have to message staff for manual processing | Connects to the Product Goal. |
| **User / scenario** | Logged-in learner, course has open seats | Clarifies usage boundaries. |
| **Expected behavior** | Submit enrollment, save validly, receive confirmation | Guides discussion and testing. |
| **Out of scope** | No payments, waitlists, or SMS yet | Prevents silent scope creep. |
| **Dependencies/risks** | Capacity API, concurrency, access permissions | Helps ordering and reduces uncertainty. |
| **Relative size** | Evaluated by Developers after refinement | Supports forecasting and slicing. |
| **Verification conditions** | No over-capacity enrollment, no duplicate enrollment | Needed to verify correct behavior. |

These fields are **practical suggestions**, not a mandatory Scrum artifact schema. Examples, document links, and decision history can be kept in an accessible location rather than copied wholesale into every ticket.

### 5.3. A User Story Is an Invitation to Conversation, Not the Entire Specification

One common phrasing:

> As a logged-in learner, I want to enroll in an available free course so that I can join learning without asking support staff.

A user story helps the team remember **who – wants what – why**. It does not yet specify what correct behavior looks like when a button is clicked twice, when the last seat is selected by two people simultaneously, or when a network error occurs. Those details must be **clarified through conversation and examples** before or during development, depending on risk.

Having all three clauses of a user story sentence should not be taken as proof that the item is ready or correct.

## 6. Product Backlog Refinement: From Large Ideas to Actionable PBIs

### 6.1. Refinement Is an Ongoing Activity

**Product Backlog refinement** is the act of **breaking down and further defining** PBIs into smaller, more precise items. It is an ongoing activity to add details such as description, order, and size. Refinement can happen through short conversations, experiments, example clarification, or collaborative sessions.

Refinement is **not a formal Scrum event with its own mandatory timebox**. A team may set a recurring cadence, but it does not need heavy ceremony if clarification already happens effectively.

A discovery and clarification flow might look like this:

~~~mermaid
flowchart TD
    A["Idea, bug, feedback, or risk"] --> B["Check against Product Goal and value"]
    B --> C{"Should it stay on the Product Backlog?"}
    C -- "Not yet / no" --> D["Defer, discard, or continue exploring"]
    C -- "Yes" --> E["Clarify behavior, data, dependencies"]
    E --> F["Split into PBIs with verifiable value"]
    F --> G["Developers size and discuss risks"]
    G --> H["PO updates order, keeps backlog transparent"]
    H --> I["Candidate for Sprint Planning when clear enough"]
    I -. "Feedback and new information" .-> B
~~~

This is only a mental model; in practice, steps can interleave. The PO may reorder items before the team finishes splitting them; Developers may propose a spike if uncertainty remains too high.

### 6.2. Who Is Accountable for Sizing PBIs?

According to the Scrum Guide, the **Developers who will be doing the work are responsible for the sizing**. The Product Owner may influence Developers by helping them understand the work and discuss trade-offs.

This does not require story points, Planning Poker, or a fixed estimation unit. Teams can use relative sizing, effort ranges, risk analysis, or appropriate flow data.

**The PO is accountable for ordering**; **Developers are responsible for sizing**. A high-value PBI that is too large is not a reason to pressure Developers into "committing to finish it now"; they can slice it or run an exploratory step first.

### 6.3. What Is Clear Enough to Select into a Sprint?

According to the Scrum Guide, PBIs that **can be Done within one Sprint** are deemed ready for selection in a Sprint Planning event; they usually acquire this degree of transparency after refinement.

A team can optionally use a checklist such as:

- Purpose, users, and value are shared in understanding.
- Core behaviors and important failure cases have verifiable examples.
- Major dependencies, constraints, and risks are identified.
- Developers understand how to create an Increment meeting the DoD within one Sprint.
- Size is small enough or has a reasonable slicing plan.

Such a checklist is sometimes called a **Definition of Ready (DoR)**, but **DoR is not a mandatory Scrum commitment or artifact**. Do not turn it into a "sign-off gate" that prevents Developers and the PO from learning through experimentation.

### 6.4. Slicing Vertically Instead of Splitting Tasks by Department

Suppose the PBI "manage all course enrollments" is too large. A valuable way to slice it:

1. Learner enrolls in **one available free course** and receives accurate results.
2. Learner views their own **enrollment history**.
3. Learner **self-cancels** an enrollment under permitted rules.
4. Learner enrolls in **paid courses** through an appropriate payment flow.

Each slice should traverse the components needed to produce usable behavior. Avoid splitting a PBI into "build database," "build backend," and "build UI" and claiming each isolated piece already delivers user value.

**Never slice by dropping correctness or mandatory Definition of Done conditions.** If the PBI "enroll when seats remain" fails to prevent over-capacity under concurrency, that slice has not achieved the promised behavior.

## 7. Ordering the Product Backlog by Value and Context

### 7.1. "Ordered" Does Not Necessarily Mean Ranked by a Single Score

The Product Backlog must be **ordered**. Scrum does not mandate a fixed prioritization formula. The Product Owner can consider:

- **User value and business outcomes:** what benefit appears when the PBI is completed?
- **Urgency / cost of delay:** if we wait another period, what opportunity is missed or what loss occurs?
- **Risk:** does doing it early prevent an incident or validate a critical assumption?
- **Dependencies:** which PBI unlocks the value of other PBIs?
- **Size and ability to deliver early:** is there a smaller slice to get feedback sooner?
- **Mandatory constraints:** security, legal obligations, quality, or critical timing.

The goal is to **be able to explain why this work should come before that work**, based on the Product Goal and current information.

### 7.2. Example of Evaluating Competing Items

Suppose the Product Goal is "Learners reliably self-enroll in free courses without manual support in routine cases."

| PBI | Impact on Product Goal | Risks / Dependencies | Reference Decision |
| --- | --- | --- | --- |
| Fix bug creating duplicate enrollment records | Protects enrollment accuracy | Can corrupt data and increase support requests | Prioritize early; urgency depends on actual impact. |
| Learner self-enrolls in an available course | Core capability | Needs capacity rules and access control | Slice and place near the top. |
| Contract tests for course data API | Enables reliable integration | Unlocks and de-risks enrollment | Order according to dependency chain; may be done early. |
| SMS class reminder | Potential value, outside current goal | Messaging provider, opt-in consent | Record and revisit later or run a small demand test. |
| Advanced reporting dashboard | Useful for admins, contributes little directly to immediate goal | Needs reliable live data first | Defer or reorder if context changes. |

If an access-control vulnerability threatens personal data, the team must handle it under **security policies and incident severity**, rather than using feature priority scores to justify waiting.

### 7.3. Cost of Delay Is One Way to Ask About Timing

**Cost of Delay (CoD)** helps discuss the economic consequence of waiting. Hypothetical example: a duplicate enrollment bug causes manual handling costs of roughly **3 million VND/week**. Delaying the fix by **2 weeks** could cost roughly:

\[
3\ \text{million VND/week}\times 2\ \text{weeks}=6\ \text{million VND}.
\]

This is an **illustrative estimate**, excluding data risks, loss of trust, and rework effort. CoD can be nonlinear, especially around deadlines or incidents. It is an **input to ordering decisions**, not a measurement with absolute precision.

Methods such as **WSJF, RICE, MoSCoW, and value–effort matrices** can be helpful if the team understands their assumptions. None of them is required by Scrum; scores do not replace the Product Owner's accountability for decisions.

### 7.4. Dependencies Change Execution Order

A high-value PBI may require a technical PBI first:

~~~mermaid
flowchart LR
    A["Verify API contract and access permissions"] --> B["Build enrollment flow"]
    B --> C["Learner self-manages enrollments"]
    D["Concurrency data testing"] --> B
    E["SMS reminder"] 
~~~

It is not always necessary to build the entire platform before building the enrollment flow. Developers can propose minimal contracts, contract tests, test doubles, or slicing approaches to reduce dependencies; afterward, real integration must still be verified before declaring an Increment Done if the DoD requires it.

The **enabling value** of foundational PBIs should be considered, while avoiding **double-counting** the full value of the end feature across every dependent item and summing them as independent benefits.

## 8. How Do Product Goal and Product Backlog Connect to a Sprint?

### 8.1. From Product Goal to Sprint Goal

In Scrum, there are three artifacts and three related commitments:

| Artifact | Commitment | Role |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Guides the product state and improvement opportunities. |
| **Sprint Backlog** | **Sprint Goal** | Clarifies the shared objective and plan within the near-term Sprint. |
| **Increment** | **Definition of Done** | Makes transparent the quality standard of the completed part of the product. |

**The Product Goal sets long-term direction**; **the Sprint Goal sets a near-term objective** contributing to that direction. One should never assume a single Sprint must complete the entire Product Goal.

### 8.2. Product Backlog Is Not the Sprint Backlog

| Aspect | Product Backlog | Sprint Backlog |
| --- | --- | --- |
| **Purpose** | What is needed to improve the product. | The goal and plan to create value in the Sprint. |
| **Commitment** | Product Goal. | Sprint Goal. |
| **Related accountability** | Product Owner is accountable for management and ordering. | Developers create and update the plan; the Scrum Team creates the Sprint Goal together. |
| **Level of detail** | Near and distant items, continually emerging and clarified. | Detailed enough for Developers to track and adapt execution. |
| **When it changes** | Whenever appropriate data, opportunities, and decisions arise. | Adapted by Developers during the Sprint to move toward the Sprint Goal. |

During **Sprint Planning**, Developers discuss value with the Product Owner and select PBIs they can complete to serve the Sprint Goal; Developers plan how to turn them into an Increment. The PO does not automatically "push" all top-priority items into a Sprint without considering capacity and the goal.

### 8.3. Sprint Review Is an Opportunity to Adapt the Product Backlog

During the **Sprint Review**, the Scrum Team and stakeholders inspect Sprint outcomes and environmental changes, discussing appropriate next steps. The Product Backlog may be adjusted based on new feedback.

For example, the enrollment Increment lets learners complete the task, yet they misunderstand the success message. The PO can move up a PBI to clarify confirmation; if users show less interest in SMS than initially assumed, the SMS PBI can be deferred or dropped.

**The Sprint Review is not a mandatory approval gate before release.** An Increment meeting the DoD can be released beforehand; the Review still serves to inspect value and direction.

### 8.4. DoD Is a Condition for Delivering Value, Not an Optional Detail

A PBI can be clarified with **acceptance criteria**; an Increment must meet the **Definition of Done**. If concurrency data tests fail, the team must not strip correctness requirements from the item just to close the PBI. Work that has not met the DoD must remain transparent and continue to be addressed in the Product Backlog.

The Product Owner can change **priorities and optional capability scope**, but must not treat security obligations, legal requirements, or mandatory quality standards as optional business choices that can be skipped to hit a delivery date.

## 9. End-to-End Scenario: Creating a Product Backlog for an Online Learning Platform

### 9.1. Context and Illustrative Product Goal

An online learning platform has a course catalog, but learners must message staff to enroll. The organization wants to bring most routine enrollment work into the product. Requests come from learners, the support team, operations, and engineering.

**Proposed Product Goal:**

> Logged-in learners can self-discover and enroll in available free courses on the web, receive accurate status updates, and avoid needing staff handling in routine cases.

To make the goal concrete, the PO and team confirm:

- **Boundary:** free courses, individual learners, supported web interface.
- **Value:** reduce wait times and manual handling, increase data reliability.
- **Capability evidence:** end-to-end enrollment flow with access protection and data consistency.
- **Usage evidence:** pilot testing with learners, observing completion rates and cases needing support.
- **Currently out of scope:** payments, proxy enrollment, waitlists, class SMS reminders.

All metrics below are **learning examples only**; for real use, the PO must verify baseline data, measurement methods, and confounding factors.

### 9.2. Initial Product Backlog

| ID | PBI / Opportunity | Value or Risk | Dependencies | Illustrative Initial Order |
| --- | --- | --- | --- | --- |
| **PB-01** | Learner views courses with open seats | Know which courses are open for enrollment. | Reliable capacity data. | 1 |
| **PB-02** | Learner submits free enrollment and sees outcome | Self-service replacing support staff. | PB-01, business rules, authorization. | 2 |
| **PB-03** | Prevent duplicate and over-capacity enrollments | Protect correctness, avoid severe bugs. | Tied to PB-02 design and testing. | Mandatory priority within the enrollment slice. |
| **PB-04** | Clear message when a course just filled up | Reduce confusion and manual support. | PB-02 failure flow. | 3; may be clarified as part of PB-02. |
| **PB-05** | Learner views their enrollment list | Reduce staff inquiries about status. | Data and access permissions. | 4 |
| **PB-06** | Learner self-cancels enrollment per rules | Expand self-service. | Cancellation rules, enrollment data. | 5 |
| **PB-07** | Experiment with SMS class reminders | Hypothesis to reduce missed sessions. | Contact data, consent permissions, integration. | Revisit after evidence |
| **PB-08** | Improve enrollment error monitoring | Reduce detection and recovery time. | System logs/metrics. | Evaluate early by risk and DoD |

This table is a **working draft for discussion**, not a commitment that all eight items will be built. Order can change as information about bugs, users, and dependencies evolves.

**Note on PB-03:** preventing duplicate enrollments may be a mandatory acceptance condition of PB-02 rather than an independent feature delivered later. If the team tracks PB-03 as a separate PBI for technical visibility, they must still ensure PB-02 is **not marked Done while mandatory correctness is unmet**. Splitting tickets cannot alter the essence of quality standards.

### 9.3. Refinement of PB-02 Using Examples

**User story:**

> As a logged-in learner, I want to enroll in an available free course so that I can join learning without asking support staff.

**Questions to clarify:**

1. Under what state and at what moment is "seats available" calculated?
2. Can one learner create two active enrollments for the same course?
3. If two people select the last seat simultaneously, what is the right outcome?
4. Who is allowed to view or modify an enrollment?
5. When saving data fails, what does the learner see, and can they retry safely?
6. Which integration, testing, and observability standards belong in the DoD?

Once the PO or domain owner confirms the rules, Developers can use Gherkin-style examples:

~~~gherkin
Feature: Learner self-enrolls in a free course

  Scenario: Successful enrollment when seats remain
    Given learner A is logged in and not enrolled in course X
    And course X has at least one seat remaining
    When A confirms enrollment in course X
    Then the system saves exactly one active enrollment for A
    And A receives a success message

  Scenario: Repeated enrollment submission
    Given learner A already has an active enrollment in course X
    When A resubmits an enrollment request for course X
    Then the system does not create a second active enrollment
    And A sees the current enrollment status

  Scenario: Competing for the last seat
    Given course X has only one seat remaining
    When two eligible learners simultaneously submit enrollment requests
    Then at most one new enrollment is confirmed
    And total active enrollments do not exceed capacity

  Scenario: Rejecting unauthorized access
    Given user B does not have permission to modify A's enrollment
    When B attempts to request modifying A's enrollment
    Then the system rejects the operation
~~~

These are behavioral examples, **not automatically executable tests**. Developers must connect them to appropriate automated tests and real verification. Scrum does not mandate Gherkin, but clear examples help the PO, Developers, and testers avoid misunderstandings.

### 9.4. Splitting PB-02 into Usable Slices

If PB-02 is still too large, the team can try:

- **Slice A:** learner enrolls in **one free course type** and sees confirmation; includes mandatory consistency, permissions, and error handling.
- **Slice B:** support an additional course type with different enrollment rules, if demand is confirmed.
- **Slice C:** improve the journey when a learner has multiple enrollments, if appropriate feedback arises.

Avoid splitting into "backend first, frontend next, testing in the following Sprint" if each piece cannot yet produce usable behavior. The Product Backlog may represent multiple item levels in a tool, but **each selected PBI should have a clear path toward part of an Increment meeting the DoD**.

### 9.5. The First Sprint and Feedback

Suppose the Scrum Team chooses the Sprint Goal:

> "Pilot learners can enroll in an available free course and receive accurate confirmation."

Based on order and refinement, Developers select suitable PBIs, create the Sprint Backlog, break down work, and integrate early. During testing, they discover concurrent request handling is harder than expected.

The team can:

1. Proactively investigate and fix the capacity update mechanism.
2. Discuss with the PO the impact on secondary Sprint scope.
3. Defer a non-essential capability such as advanced filters.
4. Preserve the DoD standard and the no-over-capacity condition.
5. Present only the parts that are genuinely Done as an Increment.

When pilot users report that the "enrollment successful" message does not clarify the course start time, the PO can reorder **PB-04**, clarify acceptance examples, and continue progressing toward the Product Goal.

### 9.6. When Is the Product Goal Considered Fulfilled?

Do not conclude the Product Goal is achieved merely because items near the top of the Product Backlog are closed. The team needs to inspect the **product state** against the original goal:

- Can target learners independently find and enroll in eligible free courses?
- Is the behavior usable within the agreed scope, meeting the DoD and mandatory controls?
- Do routine cases still require staff intervention?
- Is there evidence from testing or operation showing the expected result?
- Are there any known limitations that should be made transparent before deciding to fulfill or abandon the Product Goal?

The PO, Scrum Team, and stakeholders use this information to decide whether to keep investing, adjust the backlog, or declare the Product Goal fulfilled. If context changes make the goal no longer valuable, the Scrum Team can **transparently decide to abandon it** and move toward a next Product Goal instead of continuing to build merely because of an old plan.

## 10. Intaking New Requests Without Losing Product Backlog Focus

### 10.1. Distinguish Collecting Ideas from Committing to Build

A stakeholder saying "we need SMS right away" does not mean it is prioritized or committed into a Sprint. A lightweight intake process can be:

1. Record the need, source, and expected value.
2. Check its connection to the current Product Goal.
3. Ask about evidence, urgency, risks, dependencies, and smaller alternatives.
4. The Product Owner decides to add, reorder, leave for discovery, defer, or decline.
5. Communicate the outcome, rationale, and conditions for reconsideration.

**Not every idea has to stay on the Product Backlog forever.** An overgrown backlog with thousands of stale, low-value items makes understanding and prioritization difficult.

### 10.2. Short Request Capture Template

~~~text
Request: SMS reminder one day before class
Beneficiary: Learners who tend to forget class schedules
Expected value: Reduce missed first sessions
Evidence: Feedback from a small group, no full baseline data yet
Link to current Product Goal: Indirect; not required for self-enrollment
Risks: Messaging consent, phone number data, provider integration
Options: Interview learners or test in-app notifications first
Current decision: Keep for discovery, do not add to active Sprint
Accountable for ordering: Product Owner
~~~

There is no need to turn this template into a heavy approval form. For small, clear requests, updating the PBI alongside a direct conversation may suffice.

### 10.3. Handling Conflicting Stakeholder Priorities

Suppose business wants payments, support wants enrollment bug fixes, and engineering wants CI improvements. The PO does not have to pick a request simply because the requester holds the highest title.

They need to synthesize:

- The Product Goal and current value.
- Data risk or incident severity.
- Impact of delaying each item.
- Dependencies and slicing options.
- Capacity, DoD, and time to feedback.

Parties can openly discuss trade-offs; **the PO remains ultimately accountable for Product Backlog order**. If there is a mandatory policy or incident, the organization must still handle it under appropriate authority and procedures.

## 11. Measuring Product Backlog Effectiveness and Product Goal Progress

A neat Product Backlog in a tool does not create value by itself. Track both **progress toward the Product Goal** and the **quality of prioritization decisions**.

| Signal | Useful Question | Careful Interpretation |
| --- | --- | --- |
| **Product outcomes** | Are more learners self-enrolling and are wait times dropping? | Establish baselines and separate product impact from external factors. |
| **Increments meeting DoD** | What usable behaviors contributing to the Product Goal have been added? | Do not count tasks or mocked demos as completed Increments. |
| **Time to feedback** | How long from hypothesis to testing with suitable users? | Fast feedback from the wrong audience can still mislead decisions. |
| **Clarity of near-term PBIs** | Do Developers understand goal, conditions, risks, and size? | Do not demand full specification across distant backlog items. |
| **Cycle time / work item age** | Is active work dragging due to dependencies, scope growth, or test queues? | Use consistent measurement boundaries to surface bottlenecks. |
| **WIP / throughput** | Are too many PBIs in progress while few reach Done? | Count does not equal value; slicing affects metrics. |
| **Frequency of evidence-based reordering** | Do backlog changes come from evidence or unexamined sudden requests? | Do not treat "few changes" as automatically good; Agile requires adaptation. |
| **Assumptions disproven early** | Does the team stop investing when experiment results fall short? | Learning what not to continue building can also save resources. |

### 11.1. Distinguishing Outcome and Output

**Output** is what is delivered: forms, APIs, confirmation systems. **Outcome** is the change in user behavior or results: completing enrollment independently, fewer support contacts, less corrupted data.

Hypothetical example: the team invites **40 eligible learners** to test the new flow, of whom **28** self-enroll successfully without support. The rate in the pilot group:

\[
\frac{28}{40}\times 100\%=70\%.
\]

This **70% figure is illustrative** for a small pilot group; it is not enough to conclude all users will achieve this rate or that the Increment is the sole cause of change. The PO can combine qualitative feedback and relevant data to see which obstacles should be tackled first.

### 11.2. Do Not Measure Backlog Success by Ticket Volume

Misleading measurements to avoid:

- Counting the number of PBIs created as an achievement.
- Requiring 100% of PBIs to have story points the moment they are proposed.
- Using velocity to compare individual productivity or different Scrum Teams.
- Calling any PBI in "code complete" status delivered value.
- Treating backlog changes as planning failures.

Metrics should help the team **make better decisions, deliver reliable Increments, and learn faster**, not incentivize hiding risks or churning out tickets.

## 12. Common Anti-Patterns

| Anti-Pattern | Problem | Correction |
| --- | --- | --- |
| **Backlog is an unordered dump of all ideas** | The team cannot tell which work matters. | PO orders items by Product Goal and real evidence. |
| **Product Goal is an overly broad slogan** | No one knows what state counts as achieved. | State target users, boundaries, and future capability/outcome. |
| **Product Goal is a task list** | The team optimizes outputs without knowing value. | Focus on product state, letting the backlog express work options. |
| **PO lacks authority over ordering** | Stakeholders impose conflicting priorities. | Clarify accountability and organizational support. |
| **Story points imposed on Developers** | Sizing loses technical validity and creates false commitments. | Developers own sizing; PO provides context. |
| **Refinement becomes a rigid gatekeeping ritual** | Learning slows down; DoR is mistaken for a Scrum requirement. | Clarify continuously, enough for a Sprint, proportional to risk. |
| **Every PBI must be fully specified before starting the product** | Heavy upfront investment in details that may never be used. | Keep near items detailed and distant items conceptual. |
| **Splitting by backend/frontend/test and calling each an Increment** | Feedback arrives late and value is hard to assess. | Slice vertically with end-to-end usable behavior. |
| **Moving items not meeting DoD to Done** | False transparency, accumulating defects and risk. | Protect quality and report true status. |
| **Keeping stale, low-value PBIs forever** | Backlog bloats and creates noise in decisions. | Defer, drop, merge, or refresh based on current evidence. |
| **Picking only visible features, ignoring technical debt** | Quality and delivery speed risks accumulate. | Connect technical work to value protection and the Product Goal. |
| **Each team on the same product keeps its own backlog and goal** | Hard-to-coordinate dependencies and inconsistent priorities. | Clarify product boundaries and share one Product Backlog. |
| **Declaring the Product Goal achieved just because tickets are closed** | Product state and outcomes remain unverified. | Check usable evidence, DoD, and user results. |
| **Not reordering despite changed feedback** | Continued investment in disproven assumptions. | Use Sprint Review and fresh data to adapt the Product Backlog. |

## 13. Process for Building Your First Product Backlog

A new Scrum Team can start with a lightweight cycle:

### Step 1 — Define the Product and Product Goal

Clarify users, boundaries, and a valuable future state. The PO develops and communicates the Product Goal; the Scrum Team shares an understanding of purpose, verifiability, and constraints.

### Step 2 — Gather Opportunities, Problems, and Risks

Listen to users, stakeholders, Developers, and operations. Capture useful proposals in the Product Backlog at an appropriate level of detail. Do not assume every idea is a commitment to build.

### Step 3 — PO Orders and Explains Trade-Offs

Consider value, risk, cost of delay, dependencies, and constraints. Communicate why item A comes before B; stay ready to update when new evidence emerges.

### Step 4 — Refine the Nearest PBIs

The PO and Developers clarify behavior, ask domain questions, slice vertically, identify dependencies, and assess size. If major uncertainty remains, consider a small experiment or spike before committing larger investment.

### Step 5 — Goal-Oriented Sprint Planning

The Scrum Team crafts a Sprint Goal contributing to the Product Goal. Developers select PBIs that can be Done within the Sprint and build the Sprint Backlog. The plan adapts as new information emerges, without lowering quality standards.

### Step 6 — Deliver Increments, Inspect, and Adapt

Developers integrate and verify the Increment against the DoD. The Scrum Team and stakeholders inspect outcomes and direction; the PO updates the Product Backlog as lessons emerge. When the Product Goal is fulfilled or no longer suitable, make that decision transparent before pursuing the next goal.

~~~mermaid
flowchart TD
    PG["Product Goal: future product state"] --> PB["Ordered Product Backlog"]
    PB --> RF["Refinement: slice, clarify, size"]
    RF --> SP["Sprint Planning: select goal and work"]
    SP --> INC["Developers build Increment meeting DoD"]
    INC --> FEED["Inspect results and feedback"]
    FEED --> PB
    FEED -. "Is Product Goal still right?" .-> PG
~~~

## 14. Exercises and Discussion Scenarios

### Exercise 1 — Choosing a Better Product Goal

Three hypothetical goals:

1. "Build 12 UI pages, 9 APIs, and fix all bugs."
2. "Become the best learning platform on the market."
3. "Logged-in learners can self-discover and enroll in free courses on the web, receiving accurate results in routine cases."

**Prompt:** choose which phrasing can serve as a Product Goal and explain why. Propose one signal proving the product is moving closer to the goal.

**Hint:** option 3 is clearer on audience, capability, and boundaries. Option 1 is an output list; option 2 is too broad. You could measure end-to-end enrollment capability, cases requiring support intervention, or completion rate within an appropriate pilot group.

### Exercise 2 — Product Backlog Item or Implementation Task?

A team proposes:

- A. "Learner can view their own enrollment status."
- B. "Create the registration database table."
- C. "Support staff no longer have to manually fix duplicate enrollments."
- D. "Run integration tests preventing over-capacity."
- E. "Learner self-cancels enrollment within the allowed window."

Distinguish **product needs/capabilities**, **desired outcomes**, and **technical work**. Which items work well as standalone PBIs, and which might be tasks or DoD criteria within another PBI?

**Hint:** A and E are clear product capabilities; C is a desired outcome that may lead to a bug-fix PBI; B is typically a technical task; D can be mandatory verification work within the enrollment slice. Exact representation can vary by risk and goal, but never use separate tickets to bypass the DoD of the main feature.

### Exercise 3 — Refining an Oversized Item

Initial PBI: "Manage all course enrollments, payments, cancellations, refunds, and notifications."

Complete the following:

1. Write one user story for the first slice.
2. Identify two or three essential acceptance criteria.
3. List what falls outside this slice.
4. Point out one risk/dependency that needs early confirmation.
5. Explain why splitting by backend–frontend–QA does not enable early delivery.

**Hint:** start with free course enrollment without duplicates or over-capacity; leave payments, refunds, and SMS for later; concurrency transaction testing is mandatory to ensure slice correctness.

### Exercise 4 — Who Is Accountable?

Scenario:

| Question | Primary Accountability |
| --- | --- |
| Who is accountable for developing and communicating the Product Goal? | **Product Owner** |
| Who is accountable for ordering the Product Backlog? | **Product Owner** |
| Who is responsible for sizing the PBIs to be done? | **Developers** |
| Who selects PBIs that can be Done during Sprint Planning? | **Developers**, through discussion within the Scrum Team. |
| Who creates and updates the Sprint Backlog plan? | **Developers** |
| Who is accountable for building an Increment adhering to the DoD? | **Developers**, within the shared accountability of the Scrum Team. |
| Who helps the Scrum Team improve effectiveness and remove impediments? | **Scrum Master** supports and collaborates with the team and organization. |

Explain what consequences for self-management and transparency the Scrum Team might face if a manager dictates sizing and daily task order.

### Exercise 5 — Updating the Backlog After Feedback

The Product Goal focuses on self-enrolling in free courses. Sprint Review shows:

- The enrollment flow works and meets the DoD.
- Learners often cannot tell whether their enrollment succeeded.
- A stakeholder wants an advanced SMS feature.
- The team discovers the pipeline occasionally skips a critical test.

**Prompt:** propose how the PO should reorder items and how Developers should clarify next items. Which items directly relate to the Product Goal? Which requests should be handled as quality/risk? Is it mandatory to take on SMS immediately?

**Hint:** prioritize clarifying confirmation status if that is the user bottleneck; investigate the pipeline failure and address it according to risk/DoD; SMS can be kept for discovery or prioritized later based on value and dependencies. The PO decides ordering after consultation rather than defaulting to building the newest request right away.

### Exercise 6 — Should We Change the Product Goal?

After a trial period, the organization finds most learners prefer booking courses through partners, while direct self-enrollment demand is lower than assumed. Meanwhile, a new strategic opportunity appears.

Discuss:

1. What evidence should be gathered before concluding?
2. Has the old Product Goal been fulfilled, is it still valuable, or should it be abandoned?
3. How must the PO communicate the decision to avoid confusion?
4. Which old PBIs should be kept, deferred, dropped, or pivoted?
5. How should an active Sprint be handled if the goal is no longer valuable?

**Hint:** abandoning a Product Goal based on evidence can be sound adaptation; do not keep a goal merely because of sunk effort. For an active Sprint, do not arbitrarily swap all work. Scrum includes Sprint cancellation when the Sprint Goal becomes obsolete, and **only the Product Owner has the authority to cancel**; this is an exception, not an automatic reaction to every piece of feedback.

## 15. Product Backlog and Product Goal Self-Assessment Checklist

- [ ] The product has clearly understood boundaries, users, and stakeholders.
- [ ] The Product Goal expresses a valuable future state, not just a feature list.
- [ ] The Product Goal is communicated by the PO and shared in understanding across the Scrum Team.
- [ ] The Scrum Team focuses on one Product Goal before taking on the next.
- [ ] The Product Backlog is a consistent, transparent, and ordered source of product work.
- [ ] The PO has authority and ultimate accountability for Product Backlog order.
- [ ] Near-term PBIs have appropriately clarified value, behavior, risks, and dependencies.
- [ ] Developers own sizing and feasibility assessment.
- [ ] Large PBIs are split into slices capable of producing an Increment meeting the DoD.
- [ ] The backlog includes bugs, quality, technical debt, and discovery, not just UI features.
- [ ] Differences between Product Backlog, Sprint Backlog, and Increment are clearly understood.
- [ ] User feedback and Sprint Review outcomes can appropriately reshape the backlog.
- [ ] Security, data, and Definition of Done standards are not bypassed under priority pressure.
- [ ] Ideas that no longer hold value are deferred or dropped, not kept as eternal promises.
- [ ] When a Product Goal is fulfilled or no longer suitable, the decision is made transparent before the next goal.

This checklist helps the team discuss and improve, rather than acting as a mandatory Scrum sign-off form. Evaluate by **clarity of direction and real value delivered**, not by the number of fields filled in.

## 16. Key Takeaways

The **Product Backlog** is a Scrum artifact: an emergent, ordered list of what is needed to improve the product, serving as the single source of work undertaken by the Scrum Team. The **Product Goal** is the **commitment of the Product Backlog**: a future state of the product that provides focus for planning and inspecting progress.

The **Product Owner** is accountable for the Product Goal and effective Product Backlog management, including creating, communicating, ordering, and transparency; they may delegate work yet remain accountable. **Developers** contribute technical insight, own sizing, select feasible work during Sprint Planning, and build an Increment meeting the DoD. The **Scrum Master** helps the Scrum Team and organization work effectively with Scrum.

The backlog is not a contract to complete every ticket. It is **clarified, split, reordered, added to, or pruned** as new evidence emerges. Sprint Goals and Increments help the Scrum Team progress toward the Product Goal step by step, gather early feedback, and adapt based on evidence — true to **adaptive Agile software development**.

### Key Glossary

| Term | Meaning |
| --- | --- |
| **Product** | A vehicle to deliver value with defined boundaries, stakeholders, and users/customers. |
| **Product Backlog** | An emergent, ordered list of everything needed to improve the product in Scrum. |
| **Product Backlog Item (PBI)** | An item in the Product Backlog clarified to a level suitable for current decisions. |
| **Product Goal** | The commitment of the Product Backlog, describing a future state of the product. |
| **Product Owner** | The person accountable for maximizing product value and managing the Product Backlog effectively. |
| **Ordering** | Sequencing PBIs by value, risk, cost of delay, dependencies, and real context. |
| **Refinement** | The ongoing activity of breaking down and clarifying PBIs, updating details, order, and size. |
| **Sizing** | Assessing the size of PBIs; Developers are responsible for this in Scrum. |
| **User story** | A way of describing a need to start a conversation, not a mandatory Scrum format. |
| **Sprint Goal** | The commitment of the Sprint Backlog, representing the shared objective of the Sprint. |
| **Sprint Backlog** | The Sprint Goal, selected PBIs, and an actionable plan created/updated by Developers. |
| **Increment** | An integrated, usable step toward the Product Goal that meets the Definition of Done. |
| **Definition of Done (DoD)** | The commitment defining quality standards required for an Increment to be considered complete. |
| **Acceptance criteria** | Conditions clarifying the expected behavior/results of a specific PBI. |
| **Definition of Ready (DoR)** | An optional readiness clarification tool chosen by a team, not required by the Scrum Guide. |
| **Cost of Delay** | The cost or value lost by delaying an outcome, depending on assumptions and time. |
| **Vertical slice** | A slice of product capability cutting across all necessary components to deliver usable behavior. |
