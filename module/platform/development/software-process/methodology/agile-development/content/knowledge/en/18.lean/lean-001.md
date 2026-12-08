# Lean Thinking in Software Development

## 1. What is Lean and why does software development need Lean thinking?

A software development team can be very busy yet still deliver value slowly. Analysts are clarifying 20 requirements, developers simultaneously open multiple feature branches, testers have a huge queue, and users have to wait weeks to receive a small improvement. Everyone has "work to do," but the work system may be creating **too much work in progress, waiting time, and rework**.

**Lean (lean thinking)** is a way of viewing a work system with the goal of creating **value for customers/users**, reducing unnecessary activities, improving **work flow (flow)**, and continuously learning to deliver better value. The historical foundations of Lean are tied to the Toyota Production System and manufacturing management thinking; when applied to software, it needs to be adapted to the characteristics of knowledge work, high uncertainty, and the capacity for continuous change.

In software, Lean does not merely mean writing less code, less documentation, or cutting staffing costs. The destination is **solving the right need with the required quality, reducing waiting, and learning from feedback as early as useful**.

For example, an online learning platform receives a lot of feedback: enrolled learners find it hard to determine which lesson to take next. One reaction is to launch a large project to build a dashboard, leaderboards, AI learning recommendations, and an email system. A Lean perspective asks first:

- What specific obstacle are learners encountering?
- What is the smallest slice of change sufficient to test a hypothesis about that obstacle?
- Which steps will an item go through from idea to when learners use it?
- Across those steps, is most of the time spent on **execution** or **waiting**?
- How can we reduce feedback time without causing bugs in learning access rights, data, or experience?

Within Agile Development, Lean supports an adaptive approach: **prioritizing value, delivering product incrementally, using purposeful user stories/backlogs, and leveraging Scrum, Kanban, and XP to improve work flow**. Lean provides a lens on the system and value stream; other frameworks and practices can help realize that lens.

> **Core message:** Don't just try to make each person busier. Improve the system so that important needs move from **being properly understood** to **usable value** faster, more safely, and with less waste.

## 2. Start from value, not from a list of activities

"Value" must be viewed from the perspective of the beneficiary and the product's constraints. For an online learning platform:

| Value recipient/party | Desired value | Verifiable signals |
| --- | --- | --- |
| **Learners** | Find needed learning content, resume at the right spot, do not lose progress | Lesson continuation rate, time to find lesson, user feedback |
| **Instructors** | Know who needs support and reduce manual actions | Time to identify learners needing support, timely response rate |
| **Support team** | Resolve requests quickly without looking across multiple systems | Request handling time, status information errors |
| **Operations organization** | Maintain stable service and consistent data | Incidents, access permission errors, detection and recovery capability |
| **Product-owning organization** | Invest in the right needs and create sustainable value | User outcomes, cost to serve, controlled risk level |

A requirement does not have value merely because a stakeholder proposed it. Similarly, a technical task is not necessarily valueless because users cannot see it: fixing progress-loss bugs, patching security vulnerabilities, or improving the test pipeline can be essential conditions for creating and sustaining value.

### Output, outcome, and value-creating activities

| Concept | Example | Things to note |
| --- | --- | --- |
| **Activity** | Writing APIs, designing screens, testing | This is work that must be done; it does not yet prove value was created |
| **Output** | Releasing a "Continue learning" button | Proves a new capability was delivered |
| **Outcome** | Learners return and open the right lesson faster | Requires observing real user behavior |
| **Long-term impact** | Learners sustain progress and complete courses better | Has latency and depends on many factors beyond the feature |

Lean encourages reducing activities that do not contribute to results. However, **value is not only what appears on the interface**. Security testing, data management, and operations may not create a new feature, but they are necessary conditions for value to truly be usable and cause no harm.

### Expected value is not yet verified value

"Adding badges will make learners study more frequently" is a **hypothesis**. "In the observed sample of learners, many could not find the continue button" is a **real signal**, though it may not yet explain the entire dropout rate. Lean encourages clarifying the certainty of information and building **small learning loops** before making long-term investments.

## 3. Seven principles of Lean Software Development

In the software domain, Mary and Tom Poppendieck popularized seven principles of Lean Software Development. This is a system of thinking related to Lean; they are not seven mandatory events or seven roles of Scrum.

| Principle | Meaning | Application question in software |
| --- | --- | --- |
| **1. Eliminate waste** | Reduce work that does not create value or is unnecessary for creating value safely | "What is making users wait without improving results?" |
| **2. Amplify learning** | Gather early feedback, test hypotheses, and share understanding | "With what small slice can we test an important assumption?" |
| **3. Decide as late as possible** | Keep options open while uncertainty remains; decide before the cost of delay becomes too high | "When must we commit to avoid risk, and what do we need to know beforehand?" |
| **4. Deliver as fast as possible** | Shorten the time from need to usable software | "What is causing a slice of value to get stuck in a queue?" |
| **5. Empower the team** | Move appropriate decisions closer to the people with the knowledge and responsibility to execute | "Does the team have enough context and autonomy to solve the problem?" |
| **6. Build integrity in** | Design, integrate, test, and protect the product throughout the process | "Is quality checked while building, or pushed to the end?" |
| **7. See the whole** | Optimize the overall value stream, not just the efficiency of individual parts | "Does speeding up this team actually get value to users faster?" |

### 3.1. Eliminate waste: choose useful work before speeding up

If a team builds a large dashboard when users actually only need to know the next lesson, much effort may bring no value. Instead of increasing the number of completed screens, verify the need and deliver a meaningful slice.

"Eliminate" does not mean deleting every check. Legally required approvals, regression testing, or access management are not waste just because they take time. The right question is **whether there is a way to meet the same purpose with less waiting time and fewer redundant steps**.

### 3.2. Amplify learning: shorten feedback loops

Instead of waiting three months to deploy an entire learning-motivation system to production, the team can first test navigation difficulties through interviews, prototypes, or a small user story. After the first Increment, use user data and feedback to decide whether to expand, adjust, or stop.

A learning loop can look like this:

~~~mermaid
flowchart LR
    A["Observe need"] --> B["State falsifiable hypothesis"]
    B --> C["Experiment / Small Increment"]
    C --> D["Measure outcomes and guardrails"]
    D --> E["Learn and update backlog"]
    E --> A
~~~

If there is insufficient data or not enough users to conclude, clearly record what is still unknown. **Speed of learning** differs from **speed of release**: a feature can go out quickly yet provide no useful information if the team does not define how to evaluate it.

### 3.3. Decide as late as possible responsibly

In knowledge work, making architecture or behavior decisions without enough information can lead to costly rework. Lean encourages keeping viable options open until there is sufficient understanding or until **the time when a decision must be made**.

For example, the team does not yet know whether learners need notifications via email, app, or simply clear enrollment status. They can validate the need before building multi-channel notification infrastructure. However, decisions about protecting sensitive data, API compatibility, or integration contracts **cannot be postponed indefinitely** if they affect safe design and work has already begun.

The principle does not mean "never decide." A good practice is to record **options, risks, required information, the deadline to commit, and the accountable owner**.

### 3.4. Deliver fast through small slices and steady flow

Delivering fast does not mean forcing everyone to work overtime. It usually comes from:

- Splitting epics into **vertical value slices** that can be integrated and verified.
- Limiting Work in Progress (WIP).
- Reducing wait time for reviews, testing, integration, and business decisions.
- Automating reliable repetitive checks.
- Finishing open work before pulling in lots of new work.

If a development team opens 15 items simultaneously, each item may wait longer than when only a small number of items within capacity are worked through to Done.

### 3.5. Empowering the team does not mean abandoning responsibility

The people directly building the system often have concrete knowledge of risks, dependencies, and ways to improve. They need autonomy within the technical scope; the Product Owner remains accountable for Product Backlog ordering in Scrum; the organization still maintains mandatory rules.

An empowered team can propose splitting stories, changing testing tools, reducing WIP, or altering technical approaches **based on clearly understood goals and guardrails**, instead of asking multi-level permission for every small change.

### 3.6. Build quality in from the start

If an authorization bug is only discovered during the "final testing phase," the software has accumulated debt and fixing it can delay multiple workstreams. Lean emphasizes detecting and addressing defects **close to where they arise**, such as through automated testing, appropriate code reviews, continuous integration, contract tests, and Definition of Done.

In Scrum, an Increment must meet the DoD. In XP, practices such as automated testing, continuous integration, and refactoring support the ability to change direction without breaking quality.

### 3.7. See the whole, do not optimize parts

Suppose the backend team doubles the number of APIs completed each week, but the integration and testing queue is already overloaded. Users still wait just as long, or even longer. This is an example of **local optimization**: one part going faster does not guarantee the **overall value stream** moves faster.

Lean cares from the moment a need is recognized, selected, clarified, implemented, integrated, and tested, until value can be used and feedback returns to product decisions.

## 4. Identifying waste in software development

Lean manufacturing often refers to types of waste such as waiting, transportation, inventory, overprocessing, overproduction, excess motion, and defects. In software work, Lean Software Development authors use waste categories better suited to knowledge work: partially done work, extra features, relearning, handoffs, delays, task switching, and defects.

Do not mechanically apply manufacturing assembly-line classifications to programming. What helps is finding **actual behaviors that reduce the value stream**.

| Common waste | Manifestation in software development | Example in a learning platform |
| --- | --- | --- |
| **Partially done work** | Many unintegrated feature branches, tickets stuck between statuses | Enrollment UI is finished, but learning access/API is incomplete |
| **Extra features** | Building capabilities without a validated need | Building complex gamification when learners only struggle to find the next lesson |
| **Relearning** | Repeating investigations because knowledge is not shared and decisions are unclear | Each team infers a different meaning for the "enrolled" status |
| **Excessive handoffs** | Work passes through unnecessary queues/approvals | A small change goes through multiple departments just to reconfirm the same rule |
| **Delays/waiting** | Waiting for business answers, test environments, code reviews, or releases | Story is ready but spends five days waiting for the integration environment |
| **Task switching** | One person juggles multiple incomplete items, constantly switching context | A developer fixing authorization gets pulled into four new features |
| **Defects/rework** | Incorrect behavior or quality requiring fixing, retesting, and redeploying | Duplicate enrollments, lost progress, incorrect access permissions |

### 4.1. "Not directly value-adding" does not mean "removable"

In a value stream map, one can distinguish:

1. **Directly value-adding activities:** users receive the needed capability and outcome.
2. **Necessary activities that do not directly create visible value:** regulatory controls, security testing, data management, operations.
3. **Unnecessary activities:** waiting for re-signatures on the same content, duplicate data entry, or generating reports nobody uses.

Lean focuses on reducing the third type and **making the second type more efficient**, without sacrificing safety or quality just for a "lower time" metric.

### 4.2. Why does frequent task switching slow things down?

When a team member is working on story A and gets switched to B, then C, story A remains in WIP without producing an Increment. Time spent recalling context, syncing branches, and re-checking changes tends to increase. Resource utilization may look high, yet **the time to complete a single item** stretches out.

One way to reduce task switching is to limit work in progress, clarify the urgency of unplanned requests, and maintain a separate policy for handling incidents when needed. One should not block all urgent support just to keep WIP numbers looking pretty; product risk must still be prioritized responsibly.

## 5. Value Stream Mapping: seeing execution time and waiting time

**Value Stream Mapping (VSM)** is a way to describe the steps a requirement passes through to become usable value. In software, it can start with a specific type of work: from when a user story is accepted into the execution flow until the Increment is deployed or ready for use according to an agreed definition.

Do not map every process at once. Pick one recurring journey with sufficiently reliable data, such as **a small improvement to the learner experience**.

### 5.1. Current-state map (illustrative figures)

Suppose a team observes several similar items and builds the following table. Time is measured in **working days**, consisting of active processing time and waiting time before or between steps; the values are only examples for learning how to analyze.

| Step | Active processing time | Waiting time | What typically happens |
| --- | ---: | ---: | --- |
| Clarifying needs and acceptance criteria | 0.5 days | 4 days | Waiting for business decisions |
| Refinement, slicing, and preparing work | 1 day | 3 days | Waiting for priority order and execution capacity |
| Development and testing close to code creation | 2 days | 2 days | Task switching, branches waiting for review |
| Integration testing and fixing discrepancies | 1 day | 2 days | Test environment and API contracts |
| Release preparation / operational checks | 0.5 days | 1 day | Waiting for deployment schedule or related info |
| **Total** | **5 days** | **12 days** | **17 working days** |

This is not a standard benchmark for every Scrum Team. It only illustrates a specific workflow with agreed measurement boundaries.

~~~text
Total end-to-end time = processing time + waiting time
                      = 5 + 12
                      = 17 working days

Active processing time ratio = 5 / 17 ≈ 29.4%
Waiting time ratio           = 12 / 17 ≈ 70.6%
~~~

The 29.4% figure here is the **active processing time ratio**, not automatically "value-adding flow efficiency." To calculate the proportion of time truly adding value, the team must agree on which steps count as value-adding from the user's perspective; a mandatory activity like testing can be necessary even though it does not create a UI change.

### 5.2. Look at the diagram instead of just the table

~~~mermaid
flowchart LR
    A["Need selected"] --> B["Clarification<br/>0.5 days"]
    B --> W1["Wait<br/>4 days"]
    W1 --> C["Refinement<br/>1 day"]
    C --> W2["Wait<br/>3 days"]
    W2 --> D["Development<br/>2 days"]
    D --> W3["Wait<br/>2 days"]
    W3 --> E["Integration test<br/>1 day"]
    E --> W4["Wait<br/>2 days"]
    W4 --> F["Release prep<br/>0.5 days"]
    F --> W5["Wait<br/>1 day"]
    W5 --> G["Usable Increment"]
~~~

In this diagram, the first thing worth investigating is not necessarily making coding 10% faster. Total waiting time already exceeds execution time; improving decision flow, item preparation, integration environments, or release schedules may have a larger impact.

### 5.3. From map to improvement actions

| Observed bottleneck | Root-cause questions | Appropriate improvement experiment |
| --- | --- | --- |
| Long wait for business answers | Who has authority to confirm? Are questions repeated? | Hold frequent short clarification sessions, agree on a glossary, name decision owners |
| Near-term backlog has too many large items | Can they be sliced vertically? | Select one small user story sufficient to create usable behavior |
| Code reviews queuing up | Is WIP too high? Are suitable reviewers available? | Reduce opening new work, review small changes frequently |
| Unstable integration environment | Do tests depend on external services or stale data? | Improve CI, contract tests, test data, and error detection |
| Waiting for large-batch releases | Is it a real constraint or organizational habit? | Try small rollouts, automate repetitive steps, and manage deployment risk |

After an improvement, **re-measure using the same definitions and comparable work types**. If time drops while production bugs increase or users do not receive value, the improvement cannot be declared a success.

## 6. Flow, WIP, and pull systems

Lean cares about the speed at which work moves **through the system to Done**, not just how fast each person starts new work.

### 6.1. WIP: Work in Progress

WIP (Work in Progress) is the number of items started but not yet finished according to the flow's policy. High WIP can lead to:

- Many items waiting on the same specialist or environment.
- Team members constantly switching context.
- Integration defects only surfacing after a long time.
- Users waiting a long time to receive an Increment.

Limiting WIP helps the team prioritize **finishing before starting more**. A Kanban board may have columns "Ready → In Progress → Review/Test → Done," with limits on work in progress in one or more columns.

~~~text
BACKLOG / READY        IN PROGRESS (WIP <= 3)       REVIEW/TEST (WIP <= 2)      DONE
  Story D              Story A                      Story B                     Story X
  Story E              Story C                      Bug C                       Story Y
  Story F

Illustrative policy: when REVIEW/TEST is full, prioritize helping items
reach Done instead of pulling more stories from READY.
~~~

The numbers 3 and 2 are only **examples**, not Kanban standards. Choose limits based on team capacity, demand variability, collaboration patterns, and actual data. Adjust them when bottlenecks appear in the system.

### 6.2. How does pull differ from push?

**Push:** trying to push as many tasks onto each team member as possible, even when the downstream step is already overloaded.

**Pull:** pulling in new work only when there is capacity according to flow policies, focusing on bringing current items to Done. Pull does not mean rejecting urgent situations; the team needs clear rules for handling incidents, deadline-bound work, and different classes of service.

### 6.3. Little's Law: the relationship between WIP, throughput, and time

In a stable flow system, with consistent measurement boundaries and appropriate conditions, Little's Law expresses the relationship:

~~~text
Average WIP ≈ average throughput × average time in system

Or:
average time in system ≈ average WIP / average throughput
~~~

As a hypothetical example, a team has an average of **12 items in progress** and completes an average of **3 items per week** during a stable period. By the relationship above, the average time an item stays in the flow is approximately **4 weeks**.

This is a **relationship between averages**, not a guarantee that any particular story will finish in four weeks. If WIP or throughput changes continuously, many items are canceled, work items vary wildly in size, or measurement boundaries are inconsistent, simple division should not be used as a deadline guarantee.

### 6.4. Why does "everyone 100% busy" not equal good flow?

When every resource is scheduled to full capacity, an emergent request or integration bug can end up waiting in a long queue. Lean cares about **flow reliability and responsiveness to change**. A team needs reasonable capacity to handle emergent issues rather than trying to turn every minute into activity on a ticket.

## 7. Quality is built into the process, not "inspected in" at the end

In Lean, fixing defects later usually costs more effort because of tracing context, restoring data, modifying multiple components, and regression testing. In software, an authorization bug in an API can cause far more serious impact than missing a presentation detail.

Practices that support building quality in from the start:

| Practice | Lean purpose |
| --- | --- |
| **Clear acceptance criteria** | Reduce business misunderstandings and rework |
| **Definition of Done** | Align on quality standards so the Increment is truly usable |
| **Appropriate automated testing** | Detect discrepancies close to the time of change |
| **Continuous Integration (CI)** | Reduce large change batches and late-discovered integration bugs |
| **Contract tests** | Detect when API providers and consumers interpret contracts differently |
| **Continuous refactoring** | Keep the design easy to change as feedback arrives |
| **Small-change reviews** | Shorten queues and help surface risks |
| **Production observation** | Detect real bugs early and verify operational quality |

Lean does not require automating every test. Complex or exploratory interactions may require manual testing, user observation, and expert evaluation. The purpose is **reliable and sufficiently early feedback**, not maximizing a superficial automation percentage.

### Example: preventing duplicate enrollment

A learner clicks "Enroll" multiple times on a slow network. If the system creates two active enrollments for the same learner and course, it can corrupt learning access rights and reporting. A complete slice needs to:

- Clarify the business rule on duplicate enrollment.
- Enforce authorization checks at the authoritative boundary.
- Handle repeated or concurrent requests through an appropriate design.
- Test the integrated flow on a usable version.
- Meet DoD before declaring the item finished.

The time spent on these steps should not be treated as "waste" to cut. **Real waste** can be fixing duplicate data after release because the team skipped critical conditions at the start.

## 8. Optimizing the system by limiting batch size and dependencies

### 8.1. Large batches delay feedback

Suppose a team implements 20 changes in a long-lived branch and only runs integration testing at the end of the month. When a defect occurs, they must search across many changes. If the same team breaks work into small slices, integrates frequently, and maintains a reliable pipeline, defects can be caught closer to where they were introduced.

However, breaking work down does not mean splitting a story into "database," "API," and "UI" tasks and calling each task complete value. A **vertical slice** needs to be sufficient to verify meaningful behavior from the user or value recipient's perspective.

### 8.2. Reduce handoffs through cross-functional collaboration

If a story must move through analysis → design → development → QA → operations as separate queues, waiting time can become large. Cross-functional teams can collaborate early, use shared criteria, and check continuously to reduce "throwing documents over the wall."

Handoffs are not always redundant. An independent security decision or legal review may be necessary; the team should clarify requirements and bring that step into the flow early rather than creating a surprise blocker near release day.

### 8.3. Address bottlenecks before optimizing non-bottlenecks

If the integration test queue has a six-day wait while coding only takes two days, buying a code-generation tool to cut coding down to one day will not necessarily get features to customers sooner. Investing in test environments, contract tests, or lowering WIP may be more useful.

This is why it is necessary to **see the whole value stream** and measure end to end. Local improvements are only worth prioritizing when they improve outcomes, quality, or the effectiveness of the overall system.

## 9. A process for applying Lean in an Agile team

A practical way to start without restructuring the entire organization:

1. **Define a user goal.** For example: reduce the time a learner waits from enrollment to successfully opening the first lesson.
2. **Choose the work type and measurement boundaries.** For example: from when a PBI is selected for execution until the Increment meets DoD, or from when a request is received until the user is served.
3. **Observe the current flow.** Use several completed items, interview participants, and examine the work board; measure execution time, waiting, blockers, defects, and handoffs.
4. **Find the biggest waste/constraint.** Do not rush to optimize every stage. Pick the bottleneck impacting the value stream.
5. **State a testable improvement hypothesis.** For example, "limiting WIP in the review queue and reviewing small changes frequently will reduce waiting time."
6. **Test the improvement within a reasonable scope and timebox.** Maintain DoD, acceptance criteria, security, and guardrails.
7. **Re-measure with the same definitions.** Look at cycle time, defects, Increment quality, and user outcomes; note remaining unknowns.
8. **Keep, adjust, or stop the new practice.** Share learnings with the Product Owner, Developers, Scrum Master, and related teams.
9. **Repeat the improvement loop.** As the old bottleneck shrinks, another bottleneck may become visible.

~~~mermaid
flowchart TD
    A["Define value and boundaries"] --> B["Map current value stream"]
    B --> C["Spot waste and bottlenecks"]
    C --> D["Small improvement hypothesis"]
    D --> E["Test while keeping DoD and guardrails"]
    E --> F["Measure flow + quality + outcomes"]
    F --> G{"Reliable improvement?"}
    G -->|"Yes"| H["Standardize and share practice"]
    G -->|"Unclear/No"| I["Analyze, adjust, or stop"]
    H --> B
    I --> B
~~~

### Kaizen: small, steady improvements

**Kaizen** is the mindset of continuous improvement. In a software team, a small improvement such as clarifying review policies, reducing flaky test cases, or aligning business statuses can save many waiting hours each Sprint. Not every improvement requires a massive transformation project.

Scrum's **Retrospective** helps the team inspect effectiveness and select improvements. Kanban makes queues and work item age visible. XP improves execution quality. Lean connects these into a **learning loop about the entire system**.

## 10. End-to-end example: streamlining the "Continue learning" flow

### 10.1. Real problem to solve

An online learning platform receives feedback: after finishing the first lesson, many users do not know where to continue. The Product Owner wants to improve the rate of learners opening the next lesson within seven days, without increasing authorization bugs or losing progress.

The following numbers are **illustrative only** for the method, not real data. Suppose 1,000 eligible new learners completed the first lesson, and 320 opened the next lesson within the observation window, or **32%**.

### 10.2. Non-lean approach

The team creates an epic "Boost Learning Motivation" containing:

- A badge system.
- Leaderboards.
- Daily reminder emails.
- A personalized dashboard.
- AI model-based content recommendations.

Each technical group starts on a piece. After several weeks, many items remain unintegrated and users have received no change that can be evaluated. Even when all components eventually work, the team still does not know whether **difficulty finding the next lesson** was the main reason learners dropped off.

### 10.3. Lean-based approach

The team takes these steps:

1. Observe several returning learner sessions, check the funnel, and confirm measurement definitions.
2. Formulate a hypothesis: "Learners spend too much time finding the next lesson, so fewer continue."
3. Slice a small user story: "A learner with access rights can open the exact next lesson from the course page."
4. Agree on acceptance criteria, including access permissions, the case of already completing the last lesson, and the no-data state.
5. Use a WIP limit to finish this slice rather than starting lots of new work.
6. Integrate and test continuously, releasing to an appropriate user group.
7. Measure lesson-open rate, time to find the lesson, and quality defects, then decide the next step.

**The first value slice** is not a comprehensive gamification system. It is enough to verify a meaningful hypothesis with lower cost and risk.

### 10.4. Hypothetical experiment results

| Group | Eligible learners | Opened next lesson within 7 days | Rate |
| --- | ---: | ---: | ---: |
| Current experience | 250 | 80 | 32% |
| Experience with new action | 250 | 95 | 38% |

The observed difference is **6 percentage points**, a relative increase of **18.75%** compared to the current group. This is an **illustrative calculation**, which does not by itself prove the change caused the effect: one must examine group assignment, sample size, timing, data bias, and statistical uncertainty.

Moreover, "opening the next lesson" does not equal "learning successfully." The team can continue tracking lesson completion rate, learner feedback, and guardrails around lost progress, access rights, or navigation errors.

### 10.5. Workflow before/after improvement

Suppose after trying WIP limits, frequent reviews, and improving the integration environment, the time from starting a PBI to reaching DoD for **comparable items** drops in observed data. The team might present:

| Indicator | Before period (hypothetical) | After period (hypothetical) | What still needs verification |
| --- | ---: | ---: | --- |
| Average time in flow | 17 working days | 10 working days | Are work types and measurement comparable? |
| Average waiting time | 12 days | 5 days | Which bottleneck was actually removed? |
| Average active processing time | 5 days | 5 days | Was waiting reduced rather than cutting testing? |
| Post-release access errors | Baseline needed | Observation needed | Was quality maintained while delivering faster? |

The example shows that an improvement can come from **reducing waiting time without forcing faster coding**. However, before/after data alone does not prove causality if item size, team composition, or item difficulty changed at the same time.

### 10.6. Learning outcomes can change the backlog

If learners can now find the lesson yet still do not continue because **the second lesson is too long**, the Product Owner can prioritize testing splitting lesson content instead of building more badges. That is not a failure of Lean: the team learned early and **avoided expanding a solution whose value was unverified**.

## 11. How does Lean work with Scrum, Kanban, and XP?

Lean is not another name for Scrum, Kanban, or Extreme Programming. They have different focuses, yet they can support one another within the same software development system.

| Perspective | Scrum | Kanban | XP | What does Lean help you see? |
| --- | --- | --- | --- | --- |
| **Direction** | Product Goal, Sprint Goal, and accountabilities | Workflow and operating policies | Technical quality and development feedback | User value and whole-system optimization |
| **Coordination** | Sprints, inspection and adaptation events | Flow visibility, WIP, pull, policies | Close collaboration, small development steps | Reducing queues, handoffs, and work in progress |
| **Quality** | Increment and Definition of Done | Tracking bottlenecks/defects through flow | Tests, CI, refactoring, good engineering | Building quality in from the start, avoiding rework |
| **Feedback** | Sprint Review and frequent interactions | Workflow data, service feedback | Fast testing and technical feedback | Learning from outcomes and adjusting hypotheses |
| **Improvement** | Sprint Retrospective | Evolutionary change via measurement | Improving design, code, and practices | Kaizen across the complete value system |

### Lean in Scrum

The Product Owner can use value thinking and cost of delay to order the Product Backlog, clarify user stories, and test small slices. Developers collaborate to create an Increment that meets Definition of Done within the Sprint. Sprint Review inspects outcomes and next direction; Retrospective improves ways of working. Lean helps the whole team ask **"Is this step getting value to users sooner?"**

Scrum **does not mandate** using Planning Poker, specific WIP limits, or value stream mapping. These can be complementary techniques if they serve a purpose.

### Lean in Kanban

Kanban is particularly suited for seeing work in progress, waiting, throughput, and cycle time. Flow policies and WIP limits can help realize the Lean idea of **pulling work according to capacity and finishing before starting more**.

Do not turn a Kanban board into a place solely for moving ticket statuses to look tidy. Its value comes from seeing **real bottlenecks and handoff processes**, along with how the team uses data to change policies.

### Lean in XP

XP supports **built-in quality** and early technical feedback through testing practices, CI, refactoring, and frequent collaboration. This helps reduce rework defects, reduce the risk of change, and enable delivering small, reliable Increments.

When combining them, the team does not need to pursue "all of every method." Choose practices that address **observable problems** in the system and verify results.

## 12. Measuring Lean without chasing vanity metrics

Measurement should not merely answer "how busy was everyone?", but rather "how is value moving through the system, is quality maintained, and what are users receiving?"

| Metric | Practical definition | Caution |
| --- | --- | --- |
| **Lead time** | Time from when a request is accepted by rule until completion/delivery | Must state start/end boundaries clearly; organizations define differently |
| **Cycle time** | Time from when work starts on an item until Done | Not synonymous with pure coding time |
| **Throughput** | Number of items completed in a time period | Only meaningful when work type/size and Done are consistent |
| **WIP** | Number of items started but not yet Done | Do not hide WIP behind "locally finished" columns |
| **Work item age** | Time an active item has been in the flow | Helps spot long-waiting work before it is too late |
| **Blocked time** | Time without progress due to dependencies/blocking conditions | Should identify causes and recording policies |
| **Rework/defect rate** | Deviations causing rework or post-delivery defects | Do not use defect counts without considering severity |
| **Flow efficiency (if measurable)** | Ratio of time defined as value-adding activity to total flow time | Must clearly define "value," avoid labeling all processing time as value |
| **User outcomes** | Improved user behavior/capability | Avoid confusing surface interactions with real results |

**Do not use a single metric as an absolute target.** If only reducing cycle time, a team may slice tickets very small without creating a complete user journey. If only increasing throughput, a team may avoid hard work or lower quality. If only increasing button-click rates, the UI may cause unnecessary interactions without improving learning.

### Two types of metrics that must go together

- **Flow metrics:** observe the speed and stability of delivery.
- **Outcomes and guardrails:** observe whether users receive benefits while security, data, reliability, and privacy are not harmed.

Lean only truly helps when it improves **both flow and value**.

### Do not use metrics to evaluate individuals

Cycle time differences between stories can come from dependencies, complexity, and requirement ambiguities; they cannot be used directly to judge whether a developer performs well or poorly. Evaluating work by ticket count encourages people to hide blockers or pick easy tasks. Lean data should help the team **find problems in the system and make improvement decisions**.

## 13. Limitations and misconceptions to avoid

| Misconception | Why it is dangerous | More accurate understanding |
| --- | --- | --- |
| **"Lean means cutting staff."** | Loses knowledge and responsiveness without fixing the value stream | Lean focuses on eliminating waste and improving the system serving customers |
| **"Lean means eliminating all documentation."** | Loses business understanding, causes relearning and maintenance risks | Keep documentation sufficient, targeted to the right audience, and updated |
| **"Testing is waste because it builds no features."** | Bugs escape to production, cost more late, and cause harm | Build quality into the process, improve how verification works |
| **"Delivering fast means working overtime."** | Fatigue, more defects, lower quality | Reduce WIP, waiting, large batches, and dependencies for steady flow |
| **"Everyone must be 100% busy."** | No capacity left for emergent work; queues lengthen | Optimize the system and responsiveness, not utilization rates |
| **"Only build what customers ask for right now."** | Neglects security, technical debt, and long-term risks | Balance short-term value with quality and adaptability |
| **"More Done stories means leaner."** | Output rises without improving outcomes | Combine flow data with real user value |
| **"Deferring decisions means no architecture needed."** | Creates dependencies, technical debt, and overly late decisions | Keep options open intentionally; commit before risk exceeds threshold |
| **"Optimizing each team separately optimizes the whole product."** | Pushes work into other teams' queues | Look end to end across the value stream and overall bottlenecks |
| **"WIP limits are rigid rules even during incidents."** | Blocks handling urgent damaging issues | Have transparent policies for exceptions and assess consequences |
| **"Flow efficiency must be as close to 100% as possible."** | May drop necessary activities or distort measurement | Use as a signal to spot waiting; preserve quality and value |
| **"Lean and Agile are mutually exclusive processes."** | Misses how they complement each other | Lean is value/flow optimization thinking; Agile is adaptive feedback-driven development |

### Lean must respect the uncertainty of software

In repetitive manufacturing, a physical product may have a stable process. In digital product development, many items are exploratory, requirements can be incomplete, and new technical risks emerge. Therefore, Lean in software **does not only optimize repetitive processes**; it also optimizes **the speed of learning the right thing** and the ability to pivot solutions when needed.

A timeboxed technical spike may not build a feature right away, yet helps avoid investing in the wrong architecture. A user interview can lead a team to stop a big epic before wasting multiple Sprints. That too is the value of Lean thinking.

## 14. Practice exercise: finding waste and designing an improvement experiment

### 14.1. Scenario

A coding-learning platform team has the following process:

1. The Product Owner moves 30 user stories to Ready, even though many lack clear acceptance criteria.
2. Developers work on 12 stories simultaneously because they are encouraged that "everyone should always have work."
3. Code review usually takes three to five days due to too many open pull requests.
4. Integration testing runs manually only at the end of the Sprint because the test environment is unstable.
5. Upon release, some learners see wrong enrollment statuses; the team has to go back and fix data.
6. Management reports only show closed tasks and completed story points.
7. Users say it is hard to find the next lesson to study, yet the team still prioritizes building another large dashboard.

**Tasks:**

- Identify **at least five types of waste** and where they appear.
- Draw a value stream diagram from "need selected" to "usable Increment," noting where waiting occurs.
- Distinguish **directly value-adding work**, **mandatory work to protect value**, and **unnecessary work**.
- Propose **one user story slice** directly addressing the problem learners face.
- Choose **two small changes** to reduce WIP/waiting without lowering quality.
- Formulate **one improvement hypothesis**, defining measurement and review timing.
- State **two guardrails** the team must not sacrifice.
- Explain why "increasing total Done story points" is insufficient to prove Lean effectiveness.

### 14.2. Suggested solution

**Identifying waste:**

| Observation | Type of waste | Impact |
| --- | --- | --- |
| 30 stories pre-opened while many remain unclear | Over-preparation / relearning | Must re-ask when starting; backlog hard to prioritize |
| 12 stories worked on simultaneously | High WIP, task switching | Increases completion time and queues |
| Review taking many days | Waiting / handoffs | Changes are not integrated early |
| Integration test at Sprint end | Large batch, late defect detection | Rework and loss of early release capability |
| Wrong enrollment status after release | Defects and rework | Increases data risk and support cost |
| Measuring only tasks/points Done | Measuring output instead of outcome | May do lots of work without solving the problem |
| Building big dashboard before clarifying need | Potential extra features | Wasted effort before verifying value |

**Value slice:** "As a learner with learning access, when I reopen the course page I want to open the exact next lesson to continue without scanning the list." Rules need clarification for not-started, completed, no-permission, and unsynced progress data cases. The Increment must meet an appropriate DoD.

**Two suggested small improvements:**

1. Reduce the number of in-progress stories, set a policy **prioritizing finishing and reviewing small changes**, and observe work item age in the review queue.
2. Improve one critical integration test running in CI for the enrollment and learning-access flow, then expand based on common defects.

**Improvement hypothesis:** "If we limit WIP and process reviews daily for small changes, cycle time of similarly sized stories will decrease over the next few cycles without increasing post-release defects." Baseline, cycle time measurement rules, story types, and observation period should be recorded before testing. If the sample is small or staffing/scope changes significantly, conclusions must be cautious.

**Guardrails:** no increase in authorization or wrong learning-access bugs; no increase in lost/duplicated progress and enrollment data errors. Service reliability, learner experience, and sustainable work pace can also be added.

**Why story points are not enough:** point counts depend on estimation conventions and item sizing. A team can re-split or estimate higher without users receiving value any sooner. One needs to examine **time from start to Done, Increment quality, and user outcomes**.

### 14.3. Extension exercise: Little's Law analysis

Suppose during a stable observation period, a team has an average WIP of 9 items and an average throughput of 3 items per week. According to Little's Law, the average time an item stays in the flow is roughly:

~~~text
9 items / (3 items per week) = 3 weeks
~~~

If the team wants to reduce this time, they can try lowering WIP and removing bottlenecks. However, **one cannot claim that simply lowering WIP to 6 guarantees the time will become two weeks**, because throughput, item types, and stability can also change. This is an empirical question to test.

## 15. Checklist for applying Lean to software development

- [ ] Has the team identified **who receives value and outcomes** instead of just counting features?
- [ ] Are **hypotheses, observed data, and decisions** clearly distinguished?
- [ ] Has the **entire value stream** from need to usable Increment been examined?
- [ ] Have **waiting time, partially done work, task switching, handoffs, and rework** been identified?
- [ ] Is waste distinguished from **activities necessary for quality/security/legal compliance**?
- [ ] Is the backlog prioritized by value, risk, and early learning opportunity?
- [ ] Are epics/user stories split into **verifiable vertical slices**?
- [ ] Does the team have WIP limits or an equivalent policy to **finish before starting more**?
- [ ] Is there capability to detect defects and integrate **close to the time of change**?
- [ ] Are Definition of Done and guardrails **not lowered** for artificial speed?
- [ ] Are high-uncertainty decisions kept open intentionally, **not postponed indefinitely**?
- [ ] Are the people directly doing the work empowered to improve within their area of responsibility?
- [ ] Are **WIP, throughput, cycle time, and work item age** measured with consistent boundaries?
- [ ] Does the team also measure **user outcomes and quality**, not solely points or ticket counts?
- [ ] Does every improvement experiment have a **hypothesis, measurement, and review point**?
- [ ] Are Scrum, Kanban, and XP chosen to **solve real bottlenecks**, not just to follow method names?
- [ ] Are small improvements sustained, shared, and revisited when new evidence appears?

**Remember:** Lean thinking in software development centers on **value, flow, learning, and quality**. A Lean team is not the team with the busiest people, the most Done tickets, or the fewest testing activities; it is a team that knows how to **eliminate unnecessary work, reduce waiting time, integrate and deliver usable software, and then verify real value**. When combining Lean thinking with user stories, backlogs, Scrum, Kanban, XP, and flow metrics, Agile becomes a process of adaptive development, early feedback, and evidence-based continuous improvement.
