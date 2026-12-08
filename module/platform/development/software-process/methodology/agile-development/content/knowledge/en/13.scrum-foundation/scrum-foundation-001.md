# Scrum Is a Framework Supporting Complex Problem Solving

## 1. What Is Scrum?

**Scrum** is a **lightweight framework** that helps people, teams, and organizations generate value through **adaptive** solutions for complex problems. According to the 2020 Scrum Guide, Scrum provides a minimal structure consisting of the **Scrum Team, events, artifacts, and their associated commitments**. Within that structure, the team continuously builds the product, inspects empirical evidence, and adapts its way of working.

Key points of the definition:

- **A framework, not a detailed process for every task.** Scrum establishes essential accountabilities and inspect-and-adapt opportunities, without prescribing programming languages, architecture, testing techniques, or how every user story must be written.
- **Value creation, not merely completing tasks.** Success is not proven solely by the number of tickets, hours worked, story points, or meetings held.
- **Adaptation, not predicting everything accurately upfront.** When needs and solutions are uncertain, the team learns from usable parts of the product.
- **Solving complex problems.** Many factors are interconnected, user reactions are hard to predict, and a decision may reveal its consequences only after being tested in an appropriate environment.
- **Clear accountability and self-management within the team.** Scrum does not mean every member works arbitrarily or without coordinating with stakeholders.

For example, a team is building a course self-enrollment feature on an online learning platform. The team could write a lengthy specification covering every possibility, yet still not know whether learners understand the registration flow; at the same time, seat availability and concurrency rules might be more complex than expected. Scrum helps the team choose a near-term goal, build verifiable behavior, gather feedback, and adjust the Product Backlog.

In the **AGILE_DEVELOPMENT** module, Scrum is one way of organizing work that aligns with Agile principles: getting early feedback, delivering valuable increments, collaborating, and continuously improving. **Agile is broader than Scrum**; a team can apply an Agile mindset using other methods, and a team that holds every Scrum event can still work poorly in an adaptive sense if it does not genuinely inspect and learn from results.

## 2. Why Does Scrum Fit Complex Problems?

### 2.1. Distinguishing Predictable Work from Work with High Uncertainty

A simple or familiar problem typically has proven steps for execution. For example, updating confirmed information on a webpage under a stable process may not require a large discovery cycle.

In complex problems, many questions can only be answered reliably through **observation, experimentation, and feedback**:

| Source of Uncertainty | Illustrative Question | Evidence That Can Be Collected |
| --- | --- | --- |
| **User needs** | Do learners actually want to self-enroll? | Interviews, task observation, usage data. |
| **Business behavior** | When only one seat remains, how are two concurrent requests handled? | Confirmed examples, concurrency tests, data checks. |
| **Technical solution** | Can the current API handle the load and return consistent errors? | Spikes, integration tests, and performance measurements. |
| **Dependencies** | Does the class management system provide sufficient confirmation information? | API contracts, integration trials, discussions with owners. |
| **Market and context** | Do priorities change when entering enrollment season? | Product outcomes, stakeholder feedback, current-state data. |

A plan locked in too early can cause the team to optimize an assumption that is already wrong. Conversely, having no goals or standards makes experimentation scattered. Scrum creates a **structured cadence to stay both focused and adaptive**.

### 2.2. Empirical Process Control (Empiricism)

Scrum is founded on **empiricism**: knowledge comes from experience, and making decisions is based on what is observed. Empiricism is supported by three pillars:

| Pillar | Meaning | In Software Development |
| --- | --- | --- |
| **Transparency** | Decision-makers see the actual state of work and quality. | Backlog, Sprint Goal, progress, impediments, Done status, and risks are visible. |
| **Inspection** | Frequently examining the product, way of working, and progress toward goals. | Examining a working Increment, testing, Sprint Review, Daily Scrum. |
| **Adaptation** | Adjusting when deviations or better opportunities are detected. | Updating the Sprint Backlog, ordering the Product Backlog, improving the process. |

The three pillars do not operate in isolation. If the Done status is reported inaccurately, inspection cannot reach valid conclusions; if the team sees problems but is not allowed to adjust the plan, inspection turns into mere ceremony.

Scrum also draws on **lean thinking**: focusing on the essentials and reducing waste. For example, integrating early and clarifying necessary requirements can reduce rework, whereas starting too many unfinished features increases work in progress and wait time.

~~~mermaid
flowchart LR
    A["Transparency of goals, backlog, and quality"] --> B["Build a small Increment"]
    B --> C["Inspect results and feedback"]
    C --> D["Adapt product and way of working"]
    D --> A
~~~

### 2.3. Scrum Does Not Eliminate Planning

A Scrum Team still has a product goal, forecasts what can be accomplished, plans for the Sprint, refines the Product Backlog, and discusses dependencies. The difference is that a plan is treated as a **basis for action and learning**, not an immutable prophecy.

For example, the Sprint plans to deliver the enrollment flow. When testing reveals that handling the last seat is complex, Developers and the Product Owner can review the scope of secondary capabilities, change the technical plan, and protect the Sprint Goal. **Quality must not be reduced, nor can work that does not meet the Definition of Done be called complete.**

## 3. Behavioral Foundation: Five Scrum Values

Scrum defines five values: **Commitment, Focus, Openness, Respect, Courage**.

| Value | Meaning Within the Team | Examples of Observable Behavior |
| --- | --- | --- |
| **Commitment** | Jointly taking goals seriously and supporting one another. | Sharing responsibility for creating an Increment that meets quality standards, rather than “my part is done, that’s enough.” |
| **Focus** | Concentrating attention on the Sprint work and goal. | Limiting unrelated new work; prioritizing unblocking items close to Done. |
| **Openness** | Being transparent about work, impediments, and challenges. | Speaking up early when tests fail or an assumption has not been validated. |
| **Respect** | Respecting each other’s capabilities, contributions, and accountabilities. | QA, engineers, the Product Owner, and operations specialists are all heard. |
| **Courage** | Daring to do the right thing and address tough problems. | Raising a security risk even if it affects the release schedule. |

These five values support the Scrum pillars. For instance, transparency requires openness and courage; adaptation requires commitment to the goal rather than keeping every task unchanged merely to defend an old plan.

**Scrum is not just a meeting schedule.** If the team is afraid to say an Increment has not met DoD, or the Product Owner cannot change priorities based on evidence, following the event calendar will not yield the benefits of Scrum.

## 4. Scrum Team: One Value-Creating Unit, Not Departments Passing Work Along

In the 2020 Scrum Guide, a **Scrum Team** consists of **one Scrum Master, one Product Owner, and Developers**. The Scrum Team is **cross-functional** and **self-managing**. It is small enough to remain nimble and capable enough to complete significant work within a Sprint; typically **10 or fewer people**.

The Scrum Team has no sub-teams or internal hierarchies defined by Scrum. It is a cohesive unit focused on one product objective at a time and shares responsibility for all product-related activities, from collaborating with stakeholders to verification, operation, or maintenance as appropriate.

### 4.1. Product Owner: Maximizing Product Value

The **Product Owner (PO)** is accountable for maximizing the value of the product resulting from the work of the Scrum Team. The PO is also accountable for effective Product Backlog management, including:

- Developing and explicitly communicating the **Product Goal**.
- Creating and clearly communicating appropriate Product Backlog Items.
- **Ordering Product Backlog Items** according to goals and value.
- Ensuring the Product Backlog is transparent, visible, and understood.

The PO may delegate management activities to others, but remains **ultimately accountable**. The Product Owner is **one person, not a committee**; stakeholders may persuade using data and goals, but should not unilaterally send conflicting commitments to Developers.

**In the course enrollment example:** the PO works with users to clarify the value of self-enrollment, the priority order between basic enrollment and SMS study reminders, as well as the business rules that need confirmation.

### 4.2. Developers: Creating a Usable Increment

**Developers** are the people in the Scrum Team committed to creating any aspect of a usable Increment each Sprint. This is a **Scrum accountability**, not synonymous with only the software programmer job title. Members contributing skills in testing, design, data, infrastructure, or other disciplines to create the Increment may belong to Developers depending on how the team is organized.

Developers are accountable for:

1. Creating a plan for the Sprint — the **Sprint Backlog**.
2. Instilling quality by adhering to a **Definition of Done**.
3. Adapting their plan each day toward the **Sprint Goal**.
4. Holding each other accountable as professionals.

In the booking scenario, Developers decide how to implement concurrency control, split the work, and run integration checks; they do not unilaterally set product policies when that belongs to the PO or business specialists.

### 4.3. Scrum Master: Supporting the Scrum Team and the Organization

The **Scrum Master (SM)** is accountable for establishing Scrum as defined in the Scrum Guide and for the **Scrum Team's effectiveness**. The Scrum Master is a true leader who serves, helping the Scrum Team, Product Owner, and organization understand and apply Scrum and improve their ways of working.

Example actions:

- Helping the team self-manage and strengthen cross-functionality.
- Helping create high-value Increments that meet the Definition of Done.
- **Causing the removal of impediments** to the Scrum Team's progress.
- Ensuring all Scrum events take place and are positive, productive, and kept within the timebox.
- Helping the PO find techniques for effective Product Backlog management and Product Goal definition.
- Supporting the organization in improving interactions with the Scrum Team and adopting Scrum appropriately.

The Scrum Master is **not by default a people manager**, someone who assigns tasks to individual Developers, or the sole person obligated to fix every impediment. Developers proactively handle what is within their authority; the SM supports and connects with those who have authority when obstacles are systemic.

### 4.4. How Do the Three Accountabilities Collaborate?

| Question | Leading Accountability | How They Collaborate |
| --- | --- | --- |
| What value should the product pursue? | Product Owner | Discusses with stakeholders and Developers, using product evidence. |
| Which items are ordered on the Product Backlog? | Product Owner | Developers provide sizing, risks, and dependencies. |
| Within the Sprint, how will work be implemented technically and divided? | Developers | Discuss scope with the PO and impediments with the SM. |
| Does the Increment meet the standard of completeness? | The Scrum Team uses DoD; Developers are accountable for adhering to it when creating the Increment. | Jointly make test, integration, and quality evidence transparent. |
| Is the way Scrum operates effective? | The Scrum Master is accountable for the Scrum Team's effectiveness. | The whole team improves together; the organization supports removing impediments. |

Avoid turning the accountability table into three separate departments working in isolation. **A Scrum Team only makes sense when pursuing a shared Product Goal, inspecting results together, and collaborating continuously.**

## 5. Five Scrum Events Creating a Cadence of Inspection and Adaptation

Scrum has **five formal events**: **Sprint**, **Sprint Planning**, **Daily Scrum**, **Sprint Review**, and **Sprint Retrospective**. The Sprint is a **container** for all other events and for the work of creating an Increment.

Events create regular opportunities to inspect and adapt; they are **timeboxed** to keep their purpose clear and avoid waste. Other necessary discussions can still take place outside formal events.

### 5.1. Sprint: A Consistent Rhythm of Value Creation

A **Sprint** is a fixed-length event of **one month or less**. A new Sprint starts immediately after the conclusion of the previous Sprint. During a Sprint, all the work necessary to achieve the Product Goal — including building, integrating, testing, communicating, and inspecting results — takes place.

During the Sprint:

- No changes are made that would endanger the **Sprint Goal**.
- **Quality does not decrease**.
- The Product Backlog is refined as needed.
- Scope may be clarified and renegotiated with the Product Owner as more is learned.

Short Sprints keep the risk and cost of heading in the wrong direction from lasting too long. However, short duration does not create value by itself; the team must still produce a **Done Increment meeting DoD** with sufficient verification.

If the **Sprint Goal becomes obsolete**, the Sprint may be cancelled, and **only the Product Owner has the authority to cancel it**. This is an exceptional mechanism, not a way to end a Sprint because the team misestimated a few tasks.

### 5.2. Sprint Planning: Why, What, How?

Sprint Planning initiates the Sprint by laying out the work to be performed. The entire Scrum Team participates, and others may be invited to provide advice if needed. According to the 2020 Scrum Guide, the event addresses three topics:

1. **Why is this Sprint valuable?** The team defines the **Sprint Goal**.
2. **What can be Done this Sprint?** Developers select Product Backlog Items through discussion with the Product Owner and considering capacity.
3. **How will the chosen work get done?** Developers plan the work necessary to turn selected items into an Increment meeting the DoD.

The result is the **Sprint Backlog**, consisting of the Sprint Goal, selected Product Backlog Items, and a plan for delivering the Increment. For a one-month Sprint, Sprint Planning is timeboxed to a **maximum of eight hours**; for shorter Sprints, the event is usually shorter.

A good Sprint Goal states **a shared purpose**, not merely a copy of a task list. If the Sprint Goal is “Pilot learners can self-enroll in an available free course,” the team has a basis to negotiate when faced with a request to add a dashboard that does not serve that goal.

### 5.3. Daily Scrum: Inspecting Progress and Adapting the Plan

The **Daily Scrum** is a **15-minute event for the Developers**, aimed at inspecting progress toward the Sprint Goal and adapting the Sprint Backlog as necessary. It is held every working day of the Sprint, at the same time and place to reduce complexity.

The Daily Scrum is not required to follow the three questions “what did I do yesterday, what will I do today, are there any blockers?”. Developers may choose whatever structure and techniques they want, as long as it focuses on progress toward the Sprint Goal and produces an actionable plan for the next day of work.

Example of a useful discussion:

> “The enrollment flow has integrated UI and API, but the test for two users competing for the last seat hasn't passed yet. To reach the Sprint Goal, two people will pair to investigate the transaction; advanced filtering won't start yet.”

This is a discussion to **adapt the plan**, not a status report to the Scrum Master or managers. Detailed issues can be handled immediately after the Daily Scrum by the people involved.

### 5.4. Sprint Review: Inspecting Product Outcomes with Stakeholders

The **Sprint Review** aims to inspect the **outcome of the Sprint** and determine future adaptations. The Scrum Team presents what was accomplished relative to the Product Goal, and discusses progress, changing context, and next steps with stakeholders. The Product Backlog may be adjusted based on new understanding.

This is a **collaborative working session**, not just a one-way demo or a release approval gate. The team should bring a working Increment into the conversation; if sufficient completion evidence is lacking, limitations must be stated clearly.

For example, pilot learners discover that the “Enrollment successful” message does not make it clear when the class starts. The team can update the backlog to clarify the confirmation before prioritizing SMS study reminders.

For a one-month Sprint, the Sprint Review is timeboxed to a **maximum of four hours**. For shorter Sprints, the event is usually shorter.

### 5.5. Sprint Retrospective: Improving Quality and Effectiveness

The **Sprint Retrospective** helps the Scrum Team plan ways to increase **quality and effectiveness**. The team inspects how the last Sprint went with regards to individuals, interactions, processes, tools, and their Definition of Done, identifying the root causes of what went well and what caused difficulties.

For example, if integration testing is always blocked at the end of the Sprint because of sandbox accounts, the team might propose:

- Coordinating environment permissions early and in accordance with policy.
- Adding contract tests to CI.
- Clarifying who is responsible when an API contract changes.
- Slicing smaller pieces to integrate more frequently.

The event does not end with “sharing feelings.” One or a few actionable improvements should be selected and their effects examined in the following period. For a one-month Sprint, the Retrospective is timeboxed to a **maximum of three hours**.

### 5.6. Event Overview

| Event | Participants and Purpose | Timebox per 2020 Scrum Guide |
| --- | --- | --- |
| **Sprint** | Container for all events and work to create value. | Fixed length, 1 month or less. |
| **Sprint Planning** | Entire Scrum Team crafts Sprint Goal and creates the plan. | Maximum 8 hours for a 1-month Sprint. |
| **Daily Scrum** | Developers inspect progress toward Sprint Goal and adapt the plan. | 15 minutes every working day of the Sprint. |
| **Sprint Review** | Scrum Team and stakeholders inspect outcomes and collaborate on next steps. | Maximum 4 hours for a 1-month Sprint. |
| **Sprint Retrospective** | Scrum Team improves quality and effectiveness. | Maximum 3 hours for a 1-month Sprint. |

The numbers above are **not targets to fill all available time**. Shorter Sprints typically have shorter events, depending on actual need. Events are useful when there is transparency, inspection of the right subjects, and **evidence-based adaptation**.

## 6. Three Scrum Artifacts and Their Three Commitments

Artifacts make key information transparent so the team and stakeholders share the same basis for inspection. Under the 2020 Scrum Guide, each artifact contains a **commitment** to strengthen focus and enable measuring progress.

| Artifact | Content | Commitment | Core Question |
| --- | --- | --- | --- |
| **Product Backlog** | An emergent, ordered list of what is needed to improve the product. | **Product Goal** | What future state is the product heading toward? |
| **Sprint Backlog** | The Sprint Goal, selected Product Backlog Items, and a plan for delivering the Increment. | **Sprint Goal** | What shared purpose does this Sprint bring? |
| **Increment** | A concrete stepping stone, integrated and usable. | **Definition of Done (DoD)** | What quality must be met to be considered complete? |

### 6.1. Product Backlog and Product Goal

The **Product Backlog** is the single source of work undertaken by the Scrum Team. It does not have to consist entirely of user stories at the same level of detail; it can contain features, quality issues, risks, technical improvements, and discovery opportunities, as long as they serve the product.

The backlog is **continuously refined (refinement)**: breaking down and further defining items likely to be worked on soon. Backlog refinement **is not a separately timeboxed formal Scrum event**; the team chooses an appropriate approach.

The **Product Goal** describes a future state of the product that serves as a target for the Scrum Team to plan against. Example:

> “Eligible learners can find, enroll in, and manage courses on their own without relying on manual support in typical cases.”

The Scrum Team focuses on one Product Goal at a time; it must fulfill or abandon one objective before taking on the next. The order of the Product Backlog is updated to reflect value and new information.

### 6.2. Sprint Backlog and Sprint Goal

The **Sprint Backlog** is a plan by and for the Developers. It is a **highly visible, real-time picture** of the work, updated by Developers throughout the Sprint as more is learned, as long as it moves toward the Sprint Goal.

Example Sprint Goal:

> “Launch a pilot self-enrollment flow for an available free course with reliable confirmation.”

Selected items might include: viewing seat availability, processing enrollment, persisting data, and notifying results. During the Sprint, Developers can split items, change sequences, or adjust technical designs to achieve the goal. **The Sprint Backlog is not a frozen list immediately after Sprint Planning.**

### 6.3. Increment and Definition of Done

An **Increment** is a concrete stepping stone toward the Product Goal, additive to all prior Increments and thoroughly verified to ensure that all Increments work together. Each Increment must be **usable** and **meet the Definition of Done**.

Common points of confusion:

- A Sprint **can create multiple Increments**, not necessarily just one.
- An Increment **may be released to stakeholders prior to the Sprint Review**; the Sprint Review is not a release gate.
- **If it does not meet DoD, it does not count as an Increment**, even if the code is written or a demo appears to work.
- A UI prototype using mock data can be very helpful for learning, but it is not automatically a usable product Increment.
- When an organization has a DoD standard, the Scrum Team must follow it as a minimum; if not, the Scrum Team creates an appropriate DoD. Multiple Scrum Teams working together on the same product must mutually define and comply with the same DoD.

**DoD is different from acceptance criteria.** Acceptance criteria clarify the expected behavior of an individual Product Backlog Item; DoD is the shared quality standard determining when an Increment is complete. A team should not disguise missing security testing by deleting an acceptance criterion.

### 6.4. Illustrating Alignment

~~~mermaid
flowchart TB
    PG["Product Goal"] --> PB["Product Backlog: opportunities and improvements needed"]
    PB --> SP["Sprint Planning"]
    SP --> SG["Sprint Goal"]
    SP --> SB["Sprint Backlog: selected items + plan"]
    SG --> WORK["Developers build and adapt"]
    SB --> WORK
    DOD["Definition of Done"] --> INC["Usable Increment"]
    WORK --> INC
    INC --> REV["Sprint Review: inspect value and context"]
    REV --> PB
    WORK --> RET["Retrospective: improve way of working"]
    RET --> WORK
~~~

The diagram only summarizes relationships; the Daily Scrum and frequent interactions happen throughout the Sprint, not only along fixed arrows.

## 7. End-to-End Example: A Scrum Team Building Course Enrollment

### 7.1. Complex Problem Context

An online learning platform currently allows learners to browse courses, but requires contacting staff to enroll. The team is uncertain about several things:

- Do learners understand the online enrollment steps?
- When multiple learners select the last seat, will data remain consistent?
- Does the legacy system provide capacity data in real time or in batches?
- Which capabilities create the highest value: basic enrollment, payment, filters, or schedule reminders?

If the team chooses to build all capabilities before testing with users, time to feedback will be long and integration risk will rise. Scrum creates a cadence to **pick a near-term goal and deliver a small verifiable piece**.

### 7.2. Initial Product Goal and Product Backlog

**Illustrative Product Goal:** “Learners self-manage common course enrollment steps on the platform, reducing reliance on support staff.”

The Product Owner and Scrum Team clarify candidate items together:

| Item | Value or Risk | Illustrative Order |
| --- | --- | --- |
| A — Learners view courses with available seats | Needed to choose the right course. | High |
| B — Learners enroll and receive a result | Core value-creating behavior. | High |
| C — Prevent duplicate enrollment and over-capacity | Mandatory for accurate, trustworthy data. | High |
| D — Advanced topic filtering | Makes course discovery more convenient. | Medium |
| E — Paid course checkout | Expands into another flow, many dependencies. | Needs discovery and prioritization |
| F — SMS study reminders | Might reduce missed sessions, no demand evidence yet. | Pending validation |

The order is not a fixed truth. It changes if the Product Owner receives evidence about demand, cost of delay, or new risks. Nor can “high” be used to automatically skip mandatory security and access-control requirements.

### 7.3. Sprint Planning: Choosing a Sprint Goal

Suppose the Scrum Team uses **two-week** Sprints. Sprint Goal:

> “Pilot learners can self-enroll in an available free course and receive a reliable confirmation.”

Developers consider capacity, dependencies, and DoD to select work serving the Sprint Goal. A near-term plan might be:

1. Clarify business rules and edge cases with the Product Owner.
2. Build a UI → API → data slice capable of completing enrollment.
3. Add handling for duplicate submissions and concurrent requests.
4. Integrate, verify access permissions, and run required tests.
5. Present the Increment to a representative group of learners for validation.

These activities can overlap rather than turning into a rigid sequential process. **The reason for selecting work is the Sprint Goal**, not ensuring every engineer has plenty of tasks.

### 7.4. User Story and Acceptance Criteria

**User story:**

> As a logged-in learner, I want to enroll in an available free course so that I can start learning without contacting support staff.

Example behavior using Gherkin-like syntax:

~~~gherkin
Feature: Learner self-enrollment in a free course

  Scenario: Valid enrollment when seats are available
    Given learner A is logged in and not yet enrolled in course X
    And course X has at least one available seat
    When A confirms enrollment in course X
    Then the system saves exactly one active enrollment for A
    And A sees a success confirmation message

  Scenario: Submitting a duplicate enrollment request
    Given A already has an active enrollment for course X
    When A submits another enrollment request for course X
    Then the system does not create a second active enrollment
    And A receives the current enrollment status

  Scenario: Two learners compete for the last seat
    Given course X has only one seat left
    When two eligible learners concurrently request enrollment
    Then at most one new request is confirmed
    And the number of active enrollments does not exceed capacity

  Scenario: Unauthorized access to information
    Given user B does not have permission to view A's private enrollment
    When B requests to view A's enrollment
    Then the system denies access
~~~

This example only describes expectations; it becomes an automated test when wired to test code and executed in an appropriate system. Business rules should be confirmed with authorized stakeholders rather than left for Developers to guess.

### 7.5. During the Sprint: Learning from an Integration Failure

During integration, the team finds that two nearly concurrent requests can cause enrollment counts to exceed capacity. This is **not an optional capability to defer** if the goal is accurate enrollment. Developers review the transaction design, add concurrency tests, discuss the impact with the Product Owner, and adjust the plan if needed.

In the Daily Scrum, the team identifies this as a risk to the Sprint Goal and focuses support on it instead of starting the course-filtering feature. The Scrum Master can help connect the team with a database specialist or remove test environment impediments.

If a new request arrives to “add SMS study reminders,” the Product Owner can record it on the Product Backlog for later consideration, unless there is a sound reason and agreement to adjust current scope without harming the Sprint Goal. **Scrum encourages responsible adaptation, not accepting every incoming request immediately.**

### 7.6. DoD and Deciding Whether an Increment Exists

The Scrum Team's illustrative Definition of Done might require:

- End-to-end user flow from UI to data works in an appropriate integrated environment.
- Key acceptance criteria are verified.
- Mandatory automated and integration tests pass.
- No duplicate enrollments are created, and capacity is not exceeded under concurrent requests.
- Access permissions and privacy data are protected according to policy.
- Critical defects are resolved, and code is reviewed and integrated into the product.
- Impacted API contracts, documentation, and necessary operational runbooks are updated.

If the team lacks an environment to test concurrency, they **must not declare the whole flow Done** just because a single-user demo works. They must transparently communicate what is completed, what is blocked, and the plan to address it.

### 7.7. Sprint Review: Gathering Value Feedback

When a usable Increment exists, the Scrum Team and stakeholders inspect the enrollment flow together. Suppose learners complete the task, but mistakenly believe the success message means the course starts immediately. This finding may lead to prioritizing clearer confirmation status before building SMS reminders.

**What is learned** from users is a major part of progress. Having created an Increment does not automatically prove the product meets all business goals; usage behavior must be measured with appropriate scope and data quality.

### 7.8. Sprint Retrospective: Improving the Work System

The team examines why concurrency testing happened late. Suppose the cause was that the item was too large and the pipeline lacked concurrent data scenarios. A small improvement for the next Sprint is to create concurrency integration tests right when building the enrollment persistence slice, rather than waiting until the end of the Sprint.

Scrum provides two interconnected adaptation loops:

- **Product adaptation:** the Product Backlog evolves with value and feedback.
- **Process adaptation:** engineering, tools, and collaboration improve to deliver better Increments.

## 8. Viewing a Sprint from Start to Finish

A two-week Sprint might follow this **illustrative** flow, not a mandatory schedule:

~~~mermaid
flowchart LR
    A["Sprint Planning: select goal"] --> B["Clarify, build, and integrate"]
    B --> C["Inspect Increment and DoD"]
    C --> D["Sprint Review: product feedback"]
    D --> E["Retrospective: improve way of working"]
    E --> F["Next Sprint"]
    B -. "Daily Scrum, continuous communication" .-> B
~~~

In practice, testing, stakeholder discussions, and feedback can begin on day one rather than waiting for the Review. Sprint Review and Retrospective typically take place near the end of the Sprint, and the next Sprint begins immediately after the previous one ends.

Another view organized by activity:

| Illustrative Phase | Focused Work | Evidence or Decision |
| --- | --- | --- |
| **Start of Sprint** | Create Sprint Goal, select PBIs and plan; confirm major risks. | Clear Sprint Backlog grounded in capacity. |
| **During Sprint** | Build slices, integrate, test; Daily Scrum inspects progress. | Increment takes shape, issues are caught early. |
| **When new info arrives** | Developers adapt the plan, renegotiate scope with PO when needed. | Sprint Goal and DoD remain protected. |
| **Sprint Review** | Inspect outcomes with stakeholders, see what has value. | Feedback and Product Backlog adaptation. |
| **Retrospective** | Review collaboration, quality, dependencies. | A few concrete improvements for upcoming work. |

Avoid turning a Sprint into a “mini-waterfall” with analysis on early days, coding in the middle, and testing only at the end. Rigid phasing slows validation and increases the risk that the Increment is not Done when the Sprint ends.

## 9. How Do Scrum, Kanban, and XP Relate?

Scrum, Kanban, and XP are often mentioned together when studying Agile, but they are **not three different names for the same process**.

| Aspect | Scrum | Kanban | XP |
| --- | --- | --- | --- |
| **Focus** | A framework with accountabilities, events, and artifacts to create value via inspect–adapt. | Managing and improving workflow, predictability, and lead/completion time. | Software development values and practices emphasizing engineering and fast feedback. |
| **Cadence** | Timeboxed Sprints of one month or less; Scrum events. | Can be continuous flow, Sprints not required. | Can use short iterations and frequent engineering practices. |
| **Notable Mechanisms** | Sprint Goal, Increment, DoD, Review, and Retrospective. | Visualizing workflow, limiting WIP, pull, measuring flow. | TDD, pairing, CI, refactoring, simple design where appropriate. |
| **Complementary Strength** | Creates cadence of focus and inspection of product goals. | Highlights bottlenecks and wait times during delivery. | Helps small Increments maintain technical quality. |

A Scrum Team can **use Kanban practices** to visualize the Sprint Backlog and manage WIP, while applying **XP** to sustain continuous integration and testing. However, when claiming “we use Scrum,” the team must retain Scrum's foundational elements rather than stripping away mandatory accountabilities or events while keeping only the name.

### 9.1. Scrum Is Not Only for Software Projects

Scrum can be used in other complex problem-solving contexts, provided there is a **clear product/goal, ability to create useful Increments, and opportunities to inspect and adapt**. Still, not every kind of work benefits equally from Sprints.

A team handling continuous unexpected incidents may need flow management and urgent prioritization different from a team focused on building product capabilities. Complementary practices or a more fitting structure can be chosen, as long as quality and collaboration are assured.

## 10. How Is Scrum Progress Measured?

Agile principles treat **working software** as a primary measure of progress. In Scrum, one should combine the ability to truly finish Increments, progress toward the Product Goal, and evidence of user value.

| Signal Group | Examples | Careful Usage |
| --- | --- | --- |
| **Increment meeting DoD** | End-to-end enrollment flow, integrated and tested. | Do not equate a demo with a finished Increment. |
| **Progress toward Sprint Goal** | Remaining behaviors needed for reliable learner self-enrollment. | Check the shared goal, not just closed ticket count. |
| **Product outcomes** | Learner completion rate, support requests, time on task. | Examine context and evidence; do not jump to causal claims. |
| **Quality and reliability** | Critical defects, post-release defects, test failures. | Do not boost speed by cutting DoD or hiding bugs. |
| **Cycle time / work item age** | How long items take to finish, which items are stuck. | Define milestones consistently; use to spot bottlenecks. |
| **Throughput / WIP** | Number of Done items, number of items in progress. | Do not mistake item counts for value or varying sizes. |
| **Learning capability** | Time from hypothesis to useful feedback. | Feedback must come from relevant sources, not just internal reports. |

**Velocity** and **burndown charts** are optional forecasting/observation techniques a team may choose, **not mandatory artifacts or events in the Scrum Guide**. Story points or velocity should not be used to rank individuals or directly compare productivity across Scrum Teams, as estimation and slicing habits differ.

### 10.1. Example of Transparent Reporting

Instead of:

> “We completed 18/20 tasks; progress is at 90%.”

Say:

> “The Sprint Goal is for pilot learners to self-enroll in a free course. The happy-path enrollment and duplicate-handling flows are integrated; concurrency testing for the last seat has not passed yet, so this Increment does not yet meet DoD. The team is fixing the transaction handling, negotiated deferring advanced filtering, and will share validation results openly in the Sprint Review.”

The second statement reflects value delivery capability and risk far better than a task ratio.

## 11. Common Misconceptions and Anti-Patterns

| Anti-Pattern | Consequence | Corrective Action |
| --- | --- | --- |
| **Scrum is just having a Daily meeting every morning.** | Lacks goals, artifacts, Increments, and adaptation opportunities. | Understand the full framework; tie events to clear purpose. |
| **Scrum Master assigns tasks and evaluates every member.** | Developers lose self-management; Daily becomes management reporting. | Clarify Scrum Master accountability and Developers' planning ownership. |
| **Product Owner is a multi-person committee.** | Conflicting priorities; team does not know the final decision. | One accountable PO who listens to multiple stakeholders. |
| **Sprint Goal is 15 tickets that must close at all costs.** | Team optimizes ticket count rather than shared value. | Write a focused outcome goal; use Sprint Backlog as a flexible plan. |
| **Nothing may change during a Sprint.** | Team ignores new insights or faces late rework. | Clarify and renegotiate scope with PO while protecting Sprint Goal and DoD. |
| **Review is a meeting for the PO to “sign off” and allow release.** | Product feedback shrinks to an approval step; delivery is needlessly blocked. | Use Review to inspect outcomes and collaborate; release can be independent. |
| **Retro only lists good/bad things without action.** | Problems repeat; trust in improvement erodes. | Pick concrete improvements and track their impact next Sprint. |
| **Calling something Done before testing finishes.** | False transparency; accumulated defects and risks. | Apply a shared DoD; make unfinished work visible. |
| **Splitting Sprint into sequential analysis → code → test.** | Integration and feedback arrive only at Sprint end. | Build vertical slices; integrate and test continuously. |
| **Keeping many items in progress so everyone looks busy.** | Context switching and wait time grow; fewer finished Increments. | Limit WIP; swarm on work close to Done. |
| **Scrum requires every team to use story points.** | Decisions focus on point counts rather than value and quality. | Use suitable estimation techniques; Scrum prescribes no unit. |
| **Finishing a Sprint means everything must be released.** | Equates timebox with release strategy, increasing risk. | Increments must be usable per DoD; release timing is a separate decision. |

### 11.1. When Events Do Not Produce Adaptation

Check three questions:

1. **What became transparent?** E.g., Increment status, impediments, value, and risks.
2. **What evidence was inspected?** E.g., product behavior, integration tests, learner feedback.
3. **What was adapted?** E.g., backlog order, collaboration method, or Sprint plan.

If an event only records meeting notes without clarifying anything or supporting decisions, review how the event is facilitated and whether the right people are participating.

## 12. Starting Scrum in a Real Team

You do not need to write a hundred-page process document before trying Scrum, nor should you simply rename existing meetings. One way to start is as follows:

### Step 1 — Define the Product and Product Goal

Clarify whom the product serves, the problem to solve, and the desired future outcome. Define product boundaries clearly enough for the Product Backlog to share a common purpose.

**Example:** “Reduce reliance on staff when learners enroll in courses.”

### Step 2 — Clarify the Scrum Team and Accountabilities

Identify one Product Owner, one Scrum Master, and Developers capable of creating an Increment. Agree on how the team reaches users, missing skills, and external authority boundaries.

Do not appoint a Scrum Master merely as a meeting scheduler, or a PO merely as an order-taker without authority over product ordering.

### Step 3 — Build an Ordered Product Backlog

Gather key opportunities; order them by value, risk, dependencies, and urgency. Refine near-term items with behavior examples, acceptance criteria, and uncertainty levels.

You do not need to detail the entire distant backlog. Prioritize items that can contribute to the **first Increment and early feedback**.

### Step 4 — Establish DoD and Technical Capability

Agree on integration, testing, security, quality, and documentation standards required. Invest in appropriate CI, test, and environment mechanisms so the team can genuinely create finished Increments.

### Step 5 — Choose Sprint Length and Craft the First Sprint Goal

Select a fixed Sprint length of one month or less based on feedback needs and completion capability. At Sprint Planning, craft a focused Sprint Goal; Developers select work and create an execution plan.

Do not pack the Sprint merely because an estimation sheet says a few more story points fit.

### Step 6 — Inspect and Adapt Within the Sprint

Developers use the Daily Scrum to inspect progress and adapt their plan. The team coordinates with the PO and stakeholders whenever clarification is needed. The Scrum Master helps remove impediments and improve self-management.

### Step 7 — Inspect the Product and Improve Ways of Working

At the Review, bring results and evidence to discuss with stakeholders. At the Retrospective, choose practical improvements. Then start a new Sprint and repeat the inspect–adapt cycle.

## 13. Practical Exercises

### Exercise 1 — Identify Scrum vs. “Doing Scrum Meetings”

A team has a 15-minute Daily and two-week Sprints, yet a manager assigns individual tasks, the Product Backlog has no one accountable for ordering, the end-of-Sprint demo uses only mock UI data, and testing is deferred until a month later.

**Questions:**

1. Which elements of Scrum are missing or misunderstood?
2. Why is it hard to call the end-of-Sprint result an Increment?
3. What three things should change first to improve value delivery?

**Hint:** Clarify PO/Developers/SM accountabilities; establish a Product Goal and Sprint Goal; create a Definition of Done with in-Sprint integration and testing. Daily meetings and timeboxes alone do not create effective Scrum.

### Exercise 2 — Write a Sprint Goal from a Work List

Planned list:

- Create seat-availability check API.
- Build enrollment form.
- Add duplicate-enrollment prevention.
- Write integration tests.
- Create enrollment count dashboard.

Write a Sprint Goal focused on **one usable outcome**, choose the necessary work, and explain which item can be deferred if it does not serve the main goal.

**Reference answer:** “Pilot learners can self-enroll in an available free course and receive accurate confirmation.” The API, form, duplicate prevention, and integration tests are essential; the dashboard can be considered in another item if not required for this behavior.

### Exercise 3 — Distinguish Scrum Events

Match each situation to the appropriate event:

| Situation | Primary Event to Use |
| --- | --- |
| The team selects the Sprint Goal and deliverable work. | **Sprint Planning** |
| Developers spot a blocked item and adjust today's plan. | **Daily Scrum** (or immediate direct coordination when discovered). |
| Users try the Increment and explore next product steps with the team. | **Sprint Review** |
| The team looks for ways to reduce recurring integration bugs across Sprints. | **Sprint Retrospective** |
| The team integrates, tests, and builds the Increment. | Takes place **during the Sprint**, not a separate added event. |

### Exercise 4 — Identify Artifacts and Commitments

Suppose the team is building a scheduling app:

1. “Users can safely book and manage appointments online” belongs to which type of goal?
2. “In this Sprint, customers can book an available time slot and see the result” belongs to which type of goal?
3. Which artifact holds the list of work to achieve the Sprint objective?
4. What is the testing, integration, and security standard required before calling part of the product Done?

**Hint:** Respectively, Product Goal, Sprint Goal, Sprint Backlog, and Definition of Done. Remember the Sprint Backlog also contains the Sprint Goal and selected Product Backlog Items, not just a task list.

### Exercise 5 — Handling Mid-Sprint Changes

Mid-Sprint, a business stakeholder requests adding SMS class reminders, while Developers discover the current enrollment mechanism can create two records for one learner.

Identify:

- Which behavior is required to meet the goal and DoD?
- Which new capability needs to be ordered on the Product Backlog?
- What should the Product Owner and Developers discuss and decide?
- What impediments might the Scrum Master help remove?
- What evidence is needed before declaring the Increment complete?

**Hint:** Preventing duplicate enrollment is a correctness requirement if valid enrollment behavior was committed. SMS is an added capability that needs evidence-based prioritization. Developers assess the work and adapt the plan; the PO owns backlog ordering; the SM helps resolve impediments rather than lowering DoD.

### Exercise 6 — Evaluating Sprint Results

A Sprint has 10 selected Product Backlog Items. At Sprint end:

- 6 items meet DoD.
- 2 items have code written but are not integrated.
- 2 items have not started.

**Question:** Can the team report “80% of the Increment is complete” because eight items have code or progress? What should the Scrum Team discuss in the Review and Retrospective?

**Hint:** Do not equate “code written” with an Increment meeting DoD. Clearly report the six Done items and the scope of value they deliver, examine whether the Sprint Goal was achieved, discuss why integration fell short, and adjust the backlog and engineering approach for the next Sprint.

## 14. Self-Assessment Checklist for Applying Scrum

- [ ] The product and Product Goal are defined and commonly understood.
- [ ] The Scrum Team has one Product Owner, one Scrum Master, and Developers.
- [ ] Accountabilities of each role are clear; the team self-manages within appropriate boundaries.
- [ ] The Product Backlog is transparent, ordered, and refined as needed.
- [ ] Sprints have a fixed length of one month or less and run consecutively.
- [ ] Sprint Planning produces a focused Sprint Goal along with the Sprint Backlog.
- [ ] The Daily Scrum helps Developers inspect and adapt their plan, not become a management status report.
- [ ] The Scrum Team has mechanisms to integrate, test, and create Increments meeting DoD.
- [ ] The Sprint Review is a collaborative session grounded in outcomes and stakeholder feedback.
- [ ] The Retrospective yields actionable improvements whose impact is examined.
- [ ] Mid-Sprint scope changes are handled transparently, protecting the Sprint Goal and quality.
- [ ] Impediments, risks, and work not yet Done are communicated honestly.
- [ ] Measurement includes product value, quality, and delivery capability, not just tickets or story points.

A checklist supports discussion rather than replacing the Scrum Guide. When an item is unmet, investigate root causes and try measurable improvements instead of simply adding forms or meetings.

## 15. Summary

**Scrum is a lightweight framework for creating value when solving complex problems.** It is built on **empiricism**, **lean thinking**, the three pillars of **transparency, inspection, and adaptation**, and the five values of **commitment, focus, openness, respect, and courage**.

The Scrum Team is self-managing and cross-functional; the three accountabilities of **Product Owner, Scrum Master, and Developers** collaborate to achieve the Product Goal. Five events establish a cadence of work and learning; three artifacts together with the commitments **Product Goal, Sprint Goal, and Definition of Done** keep results and progress transparent.

What distinguishes an effective Scrum team is not using all the terminology. It is the ability to **deliver working, verified Increments, gather feedback, and adapt decisions promptly**, while continuously improving collaboration and technical quality.

### Key Terms

| Term | Meaning |
| --- | --- |
| **Scrum** | A lightweight framework that helps generate value through adaptive solutions for complex problems. |
| **Empiricism** | An approach grounded in actual experience and decisions based on observation. |
| **Transparency, Inspection, Adaptation** | The three empirical pillars of Scrum. |
| **Lean thinking** | Thinking focused on what is essential and reducing waste. |
| **Scrum Team** | A cross-functional, self-managing unit consisting of a Product Owner, a Scrum Master, and Developers. |
| **Product Owner** | The person accountable for maximizing product value and effective Product Backlog management. |
| **Scrum Master** | The person accountable for establishing Scrum and the Scrum Team's effectiveness, serving the team and organization. |
| **Developers** | Team members accountable for creating usable Increments and planning the Sprint. |
| **Sprint** | A fixed-length period of one month or less containing the work and other Scrum events. |
| **Product Backlog** | An emergent, ordered list of what is needed to improve the product. |
| **Product Goal** | A commitment describing a future state of the product that the Scrum Team works toward. |
| **Sprint Backlog** | The Sprint Goal, selected Product Backlog Items, and Developers' execution plan. |
| **Sprint Goal** | The shared objective of the Sprint, providing focus and flexibility in how it is achieved. |
| **Increment** | A concrete stepping stone toward the Product Goal that is integrated, verified, and usable. |
| **Definition of Done (DoD)** | A commitment defining the quality standard required for an Increment to be complete. |
| **Backlog refinement** | The ongoing activity of breaking down and further defining Product Backlog Items. |
| **Acceptance criteria** | Specific conditions verifying the expected behavior of an item. |
| **Impediment** | An obstacle that slows down or blocks the team from achieving its goal. |
