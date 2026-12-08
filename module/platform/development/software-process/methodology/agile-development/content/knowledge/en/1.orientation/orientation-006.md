# Agile Across the Entire Lifecycle from Discovery to Operations

> **Chapter:** Orientation  
> **Module:** `AGILE_DEVELOPMENT` — adaptive software development grounded in early feedback, incremental delivery, and continuous improvement.

A software product neither begins when a developer opens an editor nor ends when a new version is deployed. Before writing code, the team must determine which problem is worth solving; after release, the team must learn whether the solution genuinely delivers value and operates reliably. **Agile is a way of organizing decisions and work across that entire lifecycle**, using short learning cycles and usable software.

This lesson places **user stories, backlogs, Scrum, Kanban, XP, and workflow metrics** into the big picture: from problem discovery, solution shaping, building, testing, and releasing to operating and improving. The goal is to understand **when to use which practice and why**, rather than treating Agile as a fixed set of meetings.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Translate Agile values into concrete working practices across each stage of the product lifecycle.
2. Distinguish problem **discovery**, product **delivery**, and **operations**, and explain why the three activities must continuously exchange information.
3. Turn a product goal into testable hypotheses, small user stories, a prioritized backlog, and incremental releases.
4. Recognize the roles of Scrum, Kanban, and XP in coordinating work and safeguarding technical quality.
5. Choose signals, metrics, and feedback cadences to decide next steps after each product delivery.

## 2. Agile Is a Lifecycle Mindset, Not a Phase

### 2.1. From Linear Planning to a Learning Cycle

In a rigid linear approach, teams easily assume requirements are sufficiently understood upfront: gather all requirements, design everything, code, test, and hand over. For products with high uncertainty, this assumption risks discovering wrong needs or omissions far too late.

Agile prioritizes **reducing the time from an assumption to testable evidence**. Rather than waiting to finish the entire product, the team builds a small enough slice of value, verifies it with users or a realistic environment, and adjusts priorities. This does not eliminate design, documentation, planning, or risk control; those activities are carried out to an appropriate extent and updated as new information arrives.

```mermaid
flowchart LR
    A["Signals from users and business"] --> B["Discover problems and hypotheses"]
    B --> C["Shape value and backlog"]
    C --> D["Build, test, integrate"]
    D --> E["Incremental release"]
    E --> F["Operate and measure"]
    F --> G["Learn and adapt"]
    G --> B
    G --> C
```

The diagram depicts a **feedback loop**, not six sequential approval gates. A team may still be discovering next quarter's needs while deploying this week's feature and resolving an incident in the running version.

### 2.2. How Are the Four Agile Values Demonstrated?

The 2001 Agile Manifesto elevates the four items on the left while still acknowledging the value of the items on the right:

| Prioritized value | Concrete behavior across the lifecycle |
| --- | --- |
| **Individuals and interactions** over processes and tools | Product, design, development, testing, and operations communicate directly to understand problems; tools support transparency rather than replacing collaboration. |
| **Working software** over comprehensive documentation | Each increment runs, is tested, and can be demonstrated; documentation needed for operations, security, and handoff is still maintained. |
| **Customer collaboration** over contract negotiation | Regularly validate assumptions with users, buyers, or consumers; evaluate outcomes together instead of merely checking off task lists. |
| **Responding to change** over following a plan | Reorder the backlog when new evidence emerges while keeping the product goal and key constraints clear. |

The principles behind these values emphasize frequent delivery of valuable software, welcoming change, close collaboration, maintaining technical quality, sustaining pace, and inspecting regularly to improve.

**Three guiding questions for every cycle:** What **outcome** do we want to achieve? What can the smallest slice of value help **verify**? Once new data arrives, which assumption should we **keep, revise, or drop**?

## 3. An Agile Lifecycle Viewed Through Decisions and Feedback

| Activity | Question to answer | Just-enough output | Primary feedback sources |
| --- | --- | --- | --- |
| **Discovery** | Who faces what problem, and how important is it? | Evidence of need, hypotheses, measurable goals | Interviews, observation, usage data, experiments |
| **Shaping and prioritization** | Which slice of value should come first? | Product Goal, user stories, ordered backlog, acceptance criteria | Users, product owner/lead, engineering team |
| **Development and testing** | How do we deliver a usable slice with acceptable risk? | Increment meeting quality standards, tested and integrated | Automated tests, reviews, usability checks, demos |
| **Release** | How do we bring changes to users safely? | Release package, necessary guides, recovery plan | Deployment outcome, early telemetry, user feedback |
| **Operations** | Is the product stable and producing expected outcomes? | System health signals, support feedback, outcome data | Monitoring, logs, alerts, support, usage analytics |
| **Adaptation** | How does new evidence change priorities and coordination? | Updated backlog, next experiments, improvement actions | Sprint Review, Retrospective, workflow reviews |

Activities operate on **different cadences**: user research may take days; integration may happen many times a day; operational incidents require immediate response. Agile does not force all of them onto a single fixed calendar.

## 4. Continuous Discovery: Defining the Right Problem Before and During Building

### 4.1. Start with Needs and Outcomes, Not a Feature List

A request to "add a chatbot" merely describes a proposed solution. To understand its value, the team must ask: What obstacle do users face? How do they handle it today? Why is the obstacle worth solving? What signal would show the experience improved?

A useful problem statement includes **target user**, **context**, **evidenced pain point**, and **impact**. For example: "Customers booking consultations on mobile often abandon at the time-selection step; behavior logs show heavy drop-off at this step, reducing completed bookings." Even this remains an assumption to verify if the data has not yet confirmed the root cause.

Teams can use interviews, usability observation, data analysis, clickable prototypes, content tests, or limited rollouts. Each method answers a different question: interviews uncover motivation; behavioral data shows what happened; controlled experiments estimate a change's effect under suitable conditions.

### 4.2. Writing Falsifiable Hypotheses

An example hypothesis:

> If we show users available time slots right on the first screen of the booking flow, booking completion rate will rise because users will not have to go through multiple steps just to learn which times fit.

To make a hypothesis actionable, specify:

- **Target audience:** Mobile booking users.
- **Expected outcome:** Completion rate rises within the measurable cohort.
- **Guardrail metrics:** No unacceptable increase in double-bookings, booking errors, or response latency.
- **Validation plan:** Test a prototype to catch usability issues, then measure a small release on live data; if causal proof is needed, consider a controlled experiment.

Teams should also evaluate four types of uncertainty: do users **want** the solution (*value*), can they **use** it (*usability*), can the team **build** it (*feasibility*), and does it fit **business, legal, and operational** constraints (*viability*)? A well-liked prototype can still prove unviable due to cost or privacy constraints.

**Discovery and delivery can run in parallel.** While the team develops the first slice that already has sufficient evidence, product leads and other members continue investigating the next problem. Discovery feeds the backlog; operational results generate fresh questions for discovery.

## 5. From Product Goal to an Incrementally Deliverable Backlog

### 5.1. Distinguishing Goal, Output, and Outcome

- **Product Goal:** The medium-term value direction the team aims to reach, such as "users can book consultations conveniently and reliably."
- **Output:** What the team produces, such as a slot-picker screen and booking API.
- **Outcome:** Observable change in users or the system, such as higher completion rates and fewer double-bookings.
- **Impact:** Broader value for the organization or community, such as reduced manual scheduling time.

Completing many stories does not guarantee better product outcomes. Therefore, when selecting work, the team needs to link each slice of value to a hypothesis or goal.

### 5.2. User Stories Are Prompts for Conversation

Common template:

> **As a** [role], **I want** [capability], **so that** [benefit].

Example: "As a customer needing a consultation, I want to pick an available time slot on mobile so that I can complete booking without calling the call center."

This story requires further conversation about business rules, error cases, and acceptance criteria. An illustrative set of criteria:

```gherkin
Feature: Book a consultation from available time slots

  Scenario: Confirm a valid time slot
    Given the customer is viewing an available time slot
    When the customer provides required information and confirms
    Then the system creates exactly one appointment
    And the customer sees the booking code and selected time

  Scenario: Slot was just booked by someone else
    Given the customer's selected slot is no longer available upon confirmation
    When the customer submits the booking request
    Then the system does not create a duplicate appointment
    And the customer is guided to choose another slot
```

This is a sample behavior specification, not the entire test plan. The team also needs to clarify time zones, rate limits, data access permissions, keyboard or screen-reader accessibility, and handling duplicate requests over slow networks.

### 5.3. Slice Vertically Instead of Splitting by Technical Layer

Tasks like "finish database," "finish backend," and "finish frontend" may be convenient for dividing work, yet individually produce zero user value. A **vertical slice** cuts across all necessary layers to deliver usable behavior, even when scope is narrow.

For the booking flow, the team could deliver incrementally:

1. Users view open slots and successfully book **one basic appointment type** with on-screen confirmation.
2. Users receive confirmation through an appropriate channel and can view booked appointments.
3. Users can reschedule or cancel under business rules.
4. Users can choose among multiple consultation types or locations.

Each slice must meet quality standards and be usable within its scope. Avoid calling an unintegrated API "delivered value" if users still cannot complete the task.

### 5.4. Ordering the Product Backlog Based on What Was Learned

The **Product Backlog** is an ordered, evolving list of product work. Order depends not merely on stakeholder wishes, but also weighs value, risk, cost of delay, dependencies, effort, and learning potential. The Product Owner is accountable for maximizing value and effectively managing the Product Backlog in Scrum; clarifying items can be shared across the team.

**Backlog refinement** is an ongoing activity to break down items, add shared understanding, and estimate when useful. It is not a mandatory Scrum event with a fixed duration. Near-term items need to be clear enough for discussion and implementation; there is no need to detail every idea months ahead.

In Scrum, the **Definition of Done (DoD)** expresses the quality standard for an Increment to be considered complete. A team may use a *Definition of Ready* if helpful, though it is not a required Scrum component and should not turn into a bureaucratic gate.

An appropriate DoD for a web product might include: behavior and acceptance criteria verified, code reviewed and integrated, relevant tests passing, baseline security checks satisfied, necessary observability signals in place, and operational docs updated when system behavior changes. The DoD indicates **the Increment meets quality for use**, whereas **when to push to production** is a separate release decision.

## 6. Delivery: Coordinate with Scrum or Kanban, Reinforce Quality with XP

Agile is a set of values and principles; **Scrum, Kanban, and Extreme Programming (XP)** address different questions. A team can combine them without copying another organization's blueprint verbatim.

### 6.1. Scrum: Establishing a Cadence of Inspection and Adaptation Around a Shared Goal

Scrum is a lightweight framework founded on transparency, inspection, and adaptation. The **Scrum Team** comprises three accountabilities:

- **Product Owner:** Maximizes product value and is accountable for the Product Goal and Product Backlog.
- **Scrum Master:** Helps the team and organization understand and use Scrum effectively; supports removing impediments and improving effectiveness.
- **Developers:** Collectively accountable for planning Sprint execution, quality, and creating an Increment meeting the DoD; this is a Scrum accountability title, not limited strictly to coders.

A **Sprint** is a fixed period of one month or less. A Sprint cycle includes:

| Event | Core question |
| --- | --- |
| **Sprint Planning** | Why is this Sprint valuable? What can be done toward the Sprint Goal? How will the work get done? |
| **Daily Scrum** | How do Developers adjust their daily plan to move closer to the Sprint Goal? |
| **Sprint Review** | What do the Increment and changes in product context suggest about adapting the Product Backlog? |
| **Sprint Retrospective** | Which concrete actions can improve quality, effectiveness, and collaboration? |

During a Sprint, the team focuses on the **Sprint Goal**, actively adjusting plans as it learns more. Reaching the end of a Sprint does not mean every initial item must be forced through at all costs; incomplete items are not counted in the Increment. The Sprint Review is a working session with stakeholders to inspect the product and decide next steps, not merely a demo show. The Retrospective examines the **working system**, not to blame individuals.

Scrum provides a strong cadence for a product team with a goal needing periodic inspection of outcomes. It does not automatically guarantee quality code, fast deployment, or strong user feedback: the team still needs suitable engineering, discovery, and operations practices.

### 6.2. Kanban: Optimizing Active Workflow

Kanban fits when a team needs visibility into work states, control over active work count, and shorter completion times—especially useful for continuous inflows such as operational support or maintenance. An illustrative board:

```text
Backlog -> Ready -> In Progress [WIP ≤ 2] -> Review [WIP ≤ 1] -> Done
                           |                      |
                           +-- blocked? ----------+--> highlight cause
```

A **WIP limit** caps the number of work items in progress in a state or across a flow. When the Review column is full, the team prioritizes finishing work there before pulling new items. A **pull** mechanism cuts multitasking and exposes bottlenecks. Numbers like `2` or `1` above are merely examples; real limits must be tuned by the team to fit capacity and work nature.

Kanban requires explicit policies: when an item may enter each column, what defines completion, who coordinates on blockers, and how urgent requests are handled. Periodic feedback or improvement reviews remain valuable even though Kanban does not mandate fixed Sprints.

### 6.3. XP: Preserving Changeability Without Accumulating Defects

XP focuses on engineering practices enabling teams to modify software frequently and safely:

- **Test-driven development (TDD):** Write a test expressing desired behavior, implement until it passes, then improve code structure.
- **Pair programming and reviews:** Two people solve problems together or apply thorough reviews to catch mistakes and spread understanding.
- **Continuous integration (CI):** Integrate frequently and run automated tests and checks to detect integration defects early.
- **Refactoring:** Improve internal structure without changing external behavior, preventing change costs from rising indefinitely.
- **Simple design, collective code ownership, and sustainable pace:** Avoid unnecessary complexity, prevent knowledge silos in single individuals, and avoid relying on prolonged overtime.

For example: Scrum helps align on a Sprint Goal, Kanban visualizes and limits WIP inside a Sprint or operations team, while CI and TDD from XP keep slices integrating safely. Techniques complement one another; select and refine them around real problems rather than using framework names as success metrics.

### 6.4. Choosing a Combination by Situation

| Situation | Typically useful practices | What to verify |
| --- | --- | --- |
| Product team with a shared goal needing regular delivery strategy reviews | Scrum with Sprint Goal, Review, and Retrospective | Is the Increment genuinely usable and inspected with stakeholders? |
| Team handling unpredictable requests in a continuous stream | Kanban with pull policies, WIP limits, and completion-time tracking | Are queues and bottlenecks shrinking? |
| System needing frequent changes yet weak testing and high regressions | XP practices, test automation, CI, refactoring | Does feedback speed rise while stability stays protected? |
| Team building features while also handling incidents | Combine product goal cadence with a flow board and urgent-work policy | Is operational work undermining predictability or obscuring goals? |

## 7. Quality, Release, and Operations Are Part of the Loop

### 7.1. Integrate Early, Deploy Safely

An Increment meeting the DoD forms the basis for release, yet **does not have to ship to production right at Sprint end**. Releasing is a decision based on risk level, users, and deployment capabilities. Teams can apply:

1. **Continuous integration and automated testing:** Check every change as early as possible; select unit, integration, key behavioral, and security tests according to risk.
2. **Repeatable deployments:** Deployment pipelines with logs, proper access controls, and post-deploy health checks.
3. **Scoped rollouts:** Feature flags, pilot cohorts, canary releases, or staged rollouts where architecture and operations support them.
4. **Recoverability:** Know how to toggle features off, roll back, or roll forward during incidents; for data changes, plan compatibility and recovery paths ahead of time.

**Continuous delivery** refers to keeping software in a reliably releasable state, usually allowing release on demand. **Continuous deployment** automatically pushes every change passing checks straight to production. The two concepts are related yet distinct.

### 7.2. Operations Supplies Evidence on Quality and Value

Post-release, teams must watch both **technical health** and **user outcomes**:

- **Technical health:** error rate, response latency, availability, resource usage, and incident count.
- **User experience:** task completion rate, task time, drop-off rate, support tickets, and qualitative feedback.
- **Safety and responsibility:** privacy, access control, accessibility, logs free of unintended sensitive data, and applicable legal requirements.

For critical services, teams can define **SLIs** (*service level indicators*: metrics measuring service quality, such as successful request ratio) and **SLOs** (*service level objectives*: targets for those indicators over a time window). Objectives show when reliability work must take priority before adding features.

When incidents occur, learning is not just "who fixed the bug," but also: what early signals appeared, why tests or releases missed it, how to shrink blast radius, and what change prevents recurrence. **Blameless postmortems** and concrete improvement actions feed operational lessons back into the backlog.

### 7.3. Three Feedback Loops Must Coexist

| Feedback loop | Typical cadence | Question |
| --- | --- | --- |
| **Technical** | After each code change or integration | Is the change correct, safe, and free of regressions? |
| **Product** | After an experiment, release, or Sprint Review | Are users receiving value? Which hypothesis needs updating? |
| **Operations and process** | Continuous monitoring; periodic improvement reviews | Is the system reliable? Where is work stalling? What should change? |

With only technical feedback, a team can build **the right way** a feature nobody needs. With only product feedback, a team easily loses changeability to technical debt. Ignoring operations hides the true cost of what was shipped.

## 8. Measure to Make Decisions, Not to Rank Individuals

Agile measurement should serve **learning and improving the working system**. No single metric captures product success, delivery speed, and reliability on its own.

| Metric group | Examples | Helpful interpretation |
| --- | --- | --- |
| **Product outcomes** | Task completion rate, feature adoption, retention, satisfaction | Check whether changes create value for target users; pair with qualitative data. |
| **Workflow** | Lead time, cycle time, throughput, WIP, blocked item count | Spot waiting and bottlenecks; compare within the same system using consistent definitions. |
| **Delivery capability** | Deployment frequency, lead time from commit to production, change failure rate, recovery time | Assess ability to ship changes quickly and safely; commonly captured in DORA metrics. |
| **Operations** | Error rate, latency, SLO attainment, repeat incidents | Know when to address stability, performance, and resilience. |
| **Team health** | Recurring impediments, focus, collaboration, learning | Identify process problems; requires dialogue and context, never imposed quotas. |

**Distinguishing workflow metrics:**

- **Lead time:** Time from a clearly defined start point (e.g., request logged) to a clearly defined completion point (e.g., delivered). Never compare metrics if teams use different boundaries.
- **Cycle time:** Time from when work actively begins until completion; usually a subset of lead time.
- **Throughput:** Number of work items completed within a time period using consistent counting rules.
- **WIP:** Number of items started yet not finished at a given point in time.
- **Service Level Expectation (SLE):** A forecast of completion time for a work type based on historical data and a chosen confidence level; an expectation for flow management, not an absolute promise.

For example, if many items are started yet sit waiting in review, adding more coders may only lengthen the queue. The team should inspect why review is congested and lower WIP before concluding people need to "work faster." A **Cumulative Flow Diagram** helps reveal accumulating queues; a cycle-time scatter plot over time highlights outliers.

**Caution with story points and velocity:** These can serve as internal planning aids for one team if found helpful. They do not directly measure product value or individual productivity, and rarely enable meaningful comparisons across teams. Similarly, rising deployment counts are only encouraging when outcomes and reliability do not degrade.

## 9. End-to-End Example: Improving the Consultation Booking Flow

Suppose a team is developing a consultation booking product. The figures below are **strictly illustrative** to demonstrate data-informed decision-making, not empirical research numbers.

**Context:** On mobile devices, the booking flow completion rate is currently **42%** within the measured user cohort. The team aims toward **55%** over several improvement cycles without increasing double-bookings or system errors.

| Cycle | Team action | Evidence and decision |
| --- | --- | --- |
| **Discovery** | Observe sessions, interview drop-offs, read per-step exit data. | Many users need to see open slots before filling a long form. Team hypothesizes showing slots earlier reduces abandonment. |
| **Shaping** | Write user stories, define acceptance criteria, pick slice "view slots and book one type." | Backlog prioritizes a complete usable slice instead of all forms and appointment types at once. |
| **Delivery 1** | Build small UI, conflict-safe booking handling, automated tests, continuous integration. | Increment meets DoD; team inspects with user representatives at Sprint Review or equivalent product review. |
| **Scoped release** | Enable feature for selected user group, watch errors and latency, prepare kill switch. | No double-booking spike observed; completion rate in illustrative sample moves from 42% to **48%**. Cannot prove causation without controls and confidence checks. |
| **Learn and adapt** | Feedback shows confirm button is hard to notice on small screens; update backlog order. | Team prioritizes usability fix instead of immediately adding location choices. |
| **Delivery 2 & ops** | Refine UI, check accessibility, release, and continue measuring consistently. | Illustrative rate reaches **57%**; team keeps verifying sample quality, seasonality, and guardrails before confirming goal met. |

In this example, Scrum can provide goal cadence and reviews, Kanban handles bug/unplanned streams, and XP keeps tests and CI solid during fast behavior edits. More importantly, **post-release feedback drives the next priority**: the team does not blindly execute item two from the initial plan once new evidence arrives.

A concise way to frame an experimental objective:

```text
Problem       : Many users drop off before seeing open slots.
Hypothesis    : Showing slots earlier increases completion rate.
First slice   : View open slots + book one type + confirmation.
Primary metric: Successful bookings / valid booking starts.
Guardrails    : Double-booking rate, booking errors, response latency.
Decision      : Expand / adjust / stop after inspecting evidence.
```

To measure accurately, the team must define a **valid booking start**, how repeat users are counted, data sources, and the observation window. If completion rises alongside booking errors, the change cannot yet be considered successful. If the team must establish causal impact of the new design, a properly designed controlled experiment is more reliable than a simple before-and-after comparison.

## 10. Misconceptions That Break the Feedback Loop

| Misconception | Consequence | Correction |
| --- | --- | --- |
| "Doing Agile means Daily Scrums and Sprints." | Many meetings without early user value. | Start from goals, usable Increments, and real feedback; pick necessary events. |
| "Requirements must stay fixed across the whole project." | Keep building features even when initial assumptions fail. | Keep goal direction fairly stable, adapt backlog on evidence; manage change responsibly. |
| "Code complete is Done." | Testing, integration, security, and operations pile up at the end. | Agree on a DoD covering Increment quality; run testing and integration continuously. |
| "More items in progress means faster delivery." | Larger queues, context switching, and wait times. | Limit WIP, prioritize finishing work, expose bottlenecks. |
| "Discovery happens only before the project; ops only after." | Team stops learning when the product changes or incidents occur. | Maintain discovery, measurement, and operational feedback throughout the lifecycle. |
| "Velocity or story count measures individual performance." | Estimates get distorted; teams optimize numbers over value. | Use flow data to improve the system; judge the product by real outcomes. |
| "Agile means no architecture or documentation." | Modification costs and operational risk rise. | Design and document just enough for risk, update continuously; invest in engineering foundations. |

## 11. Applying This in a Newly Formed Team

You do not have to overhaul every process at once. A practical starting sequence:

1. **Agree on target outcomes:** state an evidenced problem, affected users, measurable goal, and constraints that cannot be violated.
2. **See the current workflow:** map actual steps from request to user value delivered; mark waiting, blocks, and rework.
3. **Pick one small value slice:** write a story with acceptance criteria; build, test, integrate, and release at acceptable risk.
4. **Set up feedback loops:** schedule reviews with users or stakeholders, gather post-release metrics, log operational issues.
5. **Fix one impediment per cycle:** e.g., lower WIP, add automated tests on fragile paths, or clarify completion criteria; track whether the change helps.
6. **Iterate and tune practices:** choose Scrum, Kanban, XP, or a mix based on team data, product goals, and work nature.

A team implementing Agile well is not the one with the prettiest board, most jargon, or highest story-point velocity. More trustworthy signs are **catching wrong assumptions early**, **delivering complete slices of value**, **operating reliably**, and **changing how it works when evidence warrants it**.

## 12. Key Concept Summary

| Term | Brief meaning |
| --- | --- |
| **Agile** | Values and principles supporting adaptability through collaboration, incremental delivery, and learning. |
| **Discovery** | Investigating problems, validating needs, and reducing uncertainty before heavy investment. |
| **Delivery** | Turning priorities into quality, usable Increments released when appropriate. |
| **Operations** | Keeping services running, observing quality, and feeding operational lessons back to the product. |
| **User story** | Expressing a need from the user's perspective to spark conversation about value. |
| **Product Backlog** | Ordered list of product work updated as more is learned. |
| **Increment / DoD** | Integrated product growth meeting quality definitions to be considered done. |
| **Scrum** | Framework supporting goals and inspect-and-adapt cycles via Sprints. |
| **Kanban** | Managing workflow through visualization, explicit policies, WIP, and feedback loops. |
| **XP** | Engineering practices focused on quality and frequent safe change. |
| **Outcome / Flow metrics** | Product outcome signals and metrics showing how work flows through the system. |

**Thread connecting the whole lesson:** Agile works only when information completes the full loop **need → decision → working software → operations → evidence → new decision**. That is why discovery, delivery, and operations must be treated as one unified learning system.

### Recommended Original Sources

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — the four Agile values and twelve principles.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — accountabilities, events, artifacts, and commitments in Scrum.
- [The Kanban Guide](https://kanbanguides.org/) — workflow definitions, WIP, and flow metrics.
- [DORA](https://dora.dev/) — research and guidance on software delivery and operational performance.
