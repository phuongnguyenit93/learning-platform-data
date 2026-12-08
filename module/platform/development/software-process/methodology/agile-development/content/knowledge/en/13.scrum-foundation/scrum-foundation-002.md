# Empiricism and Lean Thinking in Scrum

## 1. Why Is Scrum Founded on Empiricism and Lean Thinking?

**Scrum** is a lightweight framework that helps people, teams, and organizations generate value through adaptive solutions for complex problems. According to the Scrum Guide, Scrum is founded on **empiricism** and **lean thinking**.

These two foundations complement each other:

- **Empiricism** asserts that knowledge comes from experience and making decisions is based on what is observed. When it is impossible to predict every requirement or outcome with certainty, the team builds a small piece, inspects it, and adapts.
- **Lean thinking** reduces waste and focuses on the essentials. The team limits non-value-adding work, wait times, rework, and activities that delay feedback.

Imagine an online learning platform team receiving the request: “Increase learner return rate.” The team could plan to build a complex course recommendation engine over three months. Yet there is no evidence that learners drop off because they cannot find new courses. They might also drop off because they lose track of where they left off or have to repeat many steps.

With Scrum, the team can test a key hypothesis through a small **Increment**, such as letting learners resume from their current lesson. Only after giving relevant users a chance to try the result and reviewing feedback does the team decide whether to expand or change direction. At the same time, lean thinking helps the team avoid building an entire recommendation engine before proving it addresses the highest-priority obstacle.

This aligns with the goal of the **AGILE_DEVELOPMENT** module: adapting through early feedback, delivering incremental value, continuously improving, and appropriately using user stories, backlogs, Scrum, Kanban, XP, and workflow metrics. Scrum does not replace product thinking or technical quality; it creates an **inspect-and-adapt framework** so those decisions happen transparently.

### After This Lesson, Learners Can

1. Explain empiricism and lean thinking, along with the difference between evidence-based decision making and assumption-driven planning.
2. Interpret the three pillars of Scrum: **Transparency, Inspection, Adaptation**.
3. Connect the five Scrum values, three Scrum Team accountabilities, three artifacts, and three commitments to these two foundations.
4. Show how the Sprint and Scrum events create a rhythmic feedback loop without turning into formalistic status-reporting rituals.
5. Apply observation, waste reduction, WIP control, and feedback to improve product outcomes and work quality.

## 2. What Is Empiricism?

**Empiricism** holds that understanding a system must rely on **real experience and what is observable**, rather than assuming every factor can be known or accurately forecast upfront. In software development, teams must make decisions under uncertainty: user needs may be only partially understood, integrations encounter obstacles, technologies have unknown limits, or a delivered feature sees little use.

This does not mean **not planning** or **not reasoning before acting**. The team still needs to define goals, hypotheses, risks, verification methods, and a feasible plan with current information. The difference lies in that **plans can always be inspected and adapted based on new evidence**.

### 2.1. Distinguishing Assumptions, Observations, Interpretations, and Decisions

| Information Type | Example on an Online Learning Platform | Caution |
|---|---|---|
| **Assumption** | “Learners don't return because it's hard to find new courses.” | Not yet a fact; must specify how to test it. |
| **Observation** | “Many study sessions end before lesson completion; some learners re-enter the catalog page from the start.” | Need to know data source, scope, and event definition. |
| **Interpretation** | “Learners may be struggling to resume an unfinished lesson.” | One observation can have multiple causes. |
| **Testable hypothesis** | “If we let learners resume an unfinished lesson, more will return to study conveniently.” | Must have an observable behavior or signal to evaluate. |
| **Provisional decision** | “Prioritize piloting the ‘Resume learning’ flow before investing in course recommendations.” | Decision grounded in current evidence and open to review. |

An empirical team does not simply “try random things and see.” The team must ask **what it is trying to learn**, what data is meaningful, and what would cause the team to continue, change, or stop an approach.

### 2.2. When Is Empiricism Especially Useful?

- **Volatile needs:** users, markets, or regulations change and are hard to specify completely upfront.
- **Unclear solutions:** multiple design options exist, requiring experiments to learn what helps users.
- **Complex integrations:** actual behavior of connected systems cannot be verified from documentation alone.
- **Quality risks:** the team must observe running software, defects, performance, and operational impact.
- **Valuable feedback:** each delivered increment can be evaluated by users or stakeholders to guide the next step.

For work with stable processes, well-proven requirements, and low uncertainty, detailed forecasting can be useful. Scrum does not require rejecting reliable knowledge; teams simply should not **treat unverified assumptions as fixed facts**.

### 2.3. Empirical Decision Making Is Not Chasing Metrics Blindly

A metric can change due to a new feature, seasonality, user segments, traffic sources, or data collection issues. For example, more clicks on a “Resume learning” button do not guarantee that learners understand lessons better or complete more courses.

Therefore, teams need to combine **quantitative data, qualitative feedback, and contextual understanding**, while recognizing the limits of evidence. Empiricism calls for responsible decisions grounded in observation, not turning a dashboard into an automated decision maker.

## 3. The Three Empirical Pillars of Scrum

Scrum operationalizes empiricism through three pillars: **Transparency**, **Inspection**, and **Adaptation**. They reinforce one another in a cycle; missing one pillar easily turns learning into a formality.

~~~mermaid
flowchart LR
    A["Transparency: state and goals easily understood"] --> B["Inspection: compare against reality"]
    B --> C["Adaptation: adjust plan or way of working"]
    C --> D["New Increment and outcomes"]
    D --> A
~~~

### 3.1. Transparency — Making Reality Shared and Understood

Transparency is not simply everyone seeing a task board. **Significant information must be visible and understood consistently by those who use it.**

For example, a team has a board marking “Done” for a course registration feature, yet “Done” only means a programmer finished writing code. Testers have not checked payments, the deployment team does not know about required config changes, and the Product Owner thinks users can already use it. Everyone is looking at the same label with different meanings; actual transparency is very low.

Ways to improve transparency:

- Align on the **Product Goal**, **Sprint Goal**, Product Backlog order, and rationale for priorities.
- Have a clear **Definition of Done** so everyone understands when an Increment is truly complete.
- Surface items in progress, completed, blocked, carrying risk, or uncertain.
- Distinguish results tested with real users, results in test environments, and unverified hypotheses.
- Record key decisions, scope changes, dependencies, and reasons when needed.

**Transparency is not individual surveillance.** The goal is an accurate shared view of the product and workflow for joint decision making, not adding more tracking boards or requiring minute-by-minute status reports.

### 3.2. Inspection — Inspecting Frequently to Detect Deviations

**Inspection** means frequently checking Scrum artifacts and progress toward agreed goals to detect undesirable variances or problems. Inspection must happen often enough that issues do not accumulate, yet not so often that it gets in the way of the work.

During a Sprint, the team can inspect:

- Actual progress toward the **Sprint Goal**, not just hours logged.
- Whether the Increment meets the **Definition of Done** and expected user behavior.
- Whether the Product Backlog still reflects current priorities, feedback, and risks.
- Whether impediments such as dependencies, high WIP, regressions, or pending decisions are growing.
- Whether user feedback supports the initial value hypothesis.

Inspection must go hand in hand with the ability to see the truth. A meeting where members only dare report “everything is fine” to avoid blame will rarely help the team detect variances.

### 3.3. Adaptation — Adjusting When Learning Something New

When inspection reveals that outcomes or practices fall outside acceptable limits, the team must **adapt promptly** to minimize further deviation.

Examples:

- **Product:** feedback shows learners want to resume unfinished lessons more than receive extra course suggestions, so the Product Owner reorders the backlog.
- **Scope:** external login integration proves more complex than expected; Developers and the Product Owner clarify or renegotiate Sprint work while protecting the Sprint Goal.
- **Quality:** authentication bugs recur; the team adds appropriate tests, fixes root causes, and updates the Definition of Done if needed.
- **Collaboration:** many items wait for testing; the team tries reducing WIP, supports early testing, and reviews the effect after a few cycles.

**Inspection without adaptation usually produces only reports.** Conversely, constantly changing direction without inspecting results is not empiricism either: the team must know why it is changing and how it will evaluate the new decision.

### 3.4. Example of the Three Pillars on One Item

Suppose the team develops a “Resume from latest lesson” feature:

| Pillar | Action | Expected Outcome |
|---|---|---|
| Transparency | Story clearly states user and acceptance criteria; DoD includes progress recovery, sync, and access-control tests. | Everyone understands what counts as complete. |
| Inspection | Have learners try the Increment; observe if they find the button, open the right lesson, and resume across devices. | Uncover right/wrong assumptions and behavioral defects. |
| Adaptation | If many learners miss the button, test a different presentation; if sync causes bugs, fix it before expanding. | Next decisions are grounded in observed issues. |

The three pillars repeat continuously as the product evolves; they are not three one-time phases.

## 4. Lean Thinking in Scrum

**Lean thinking** focuses on what is essential to create value and reduces **waste**. In software development, waste is not only unnecessary physical motion, but also work started but unfinished, unused features, waiting, handoffs that cause misunderstanding, repeated bug fixes, or investing too early in an option of unproven value.

Lean **does not mean cutting people, skipping testing, or forcing more tasks into a day**. An activity that looks like it adds no new visible feature — such as security testing, infrastructure improvements, or discussing acceptance criteria — can still be essential to protect value and reduce long-term risk.

### 4.1. Identifying Waste in Software Delivery

| Potential Waste | Symptom | Improvement Question |
|---|---|---|
| **Overbuilding** | Creating many screens and options before verifying users need them. | Is there a smaller slice that validates value sooner? |
| **Waiting** | Stories waiting for approval, environments, testing, or business decisions. | What inputs are missing and can be clarified earlier? |
| **Excessive work in progress** | Ten stories “in progress” yet none reach Done. | Can we stop starting new work to finish existing work? |
| **Handoffs and context switching** | Multiple groups pass documents back and forth, each interpreting them differently. | Who needs to talk directly and agree on examples upfront? |
| **Defects and rework** | Late integration exposes business errors or flawed designs. | Can we integrate, verify, or gather feedback earlier? |
| **Unnecessary processing** | Ceremonies, reports, or documents that do not support decisions. | Who does this activity help understand or change something? |
| **Unshared knowledge** | Only one person understands a key component, making the whole team wait. | Can we pair, review code, or standardize necessary operations? |

This list reflects **practical symptoms**, not a single rubric to score a team. Waste depends on context: documentation needed for safe operations should not be eliminated just because it looks like indirect work.

### 4.2. Reducing Batch Size

Delivering an overly large feature can delay feedback by weeks. **Small, usable product increments** typically help:

- Verify behavior and value earlier.
- Reduce the amount of code integrated at once.
- Limit the blast radius when an assumption is wrong.
- Keep more options open when priorities shift.

For example, rather than building an entire “personalized learning” system, the team can test step by step: display the latest lesson, allow resuming progress, and then gather feedback on next-lesson suggestions. What matters is **slicing by verifiable outcome**, rather than slicing into database, API, and UI layers without a complete user flow.

### 4.3. Limiting WIP and Prioritizing Finishing

**Work in Progress (WIP)** is the amount of work currently underway but not yet complete under the agreed definition. High WIP can keep everyone busy while work constantly switches context and waits on others.

Example:

~~~text
Ready  ->  In Development  ->  In Testing  ->  Done
              WIP: 3             WIP: 2
~~~

Illustrative limits are not Scrum rules. Teams may use **Kanban flow management practices alongside Scrum** when useful. If testing is bottlenecked, helping move stories to Done usually creates more value than starting new features.

Scrum does not mandate a WIP limit, but paying attention to unfinished work aligns with lean thinking and helps teams maintain a sustainable pace.

### 4.4. Building Quality In

“Reducing waste” must not lead to dropping tests or ignoring technical debt. When defects are caught late, the team spends extra time finding root causes, fixing, and retesting; that can be a major source of waste.

Practices that commonly reduce rework include appropriate automated testing, continuous integration, code review, simple design, refactoring, and checking acceptance criteria early. Scrum does not prescribe a specific set of engineering practices; teams may combine **XP** practices to keep the Increment safe to change.

## 5. How Empiricism and Lean Support Each Other

The two foundations answer different questions while jointly serving value.

| Question | Empirical Lens | Lean Lens |
|---|---|---|
| **What should we do next?** | Grounded in hypotheses, evidence, feedback, and current priorities. | Focus on the highest-value slice; avoid unnecessary expansion. |
| **At what scale?** | Pick something small enough to learn early and reduce wrong-assumption risk. | Reduce batch size, WIP, and waiting time. |
| **When do we know we are wrong?** | Frequently inspect the Increment and real outcomes. | Shorten the time from problem detection to resolution. |
| **How is progress judged?** | Examine usable software, outcomes, and evidence. | Examine workflow, quality, and reducible waste. |
| **What if context changes?** | Adapt the Product Backlog or plan based on what was learned. | Avoid over-investing early in unneeded work; preserve the ability to pivot. |

This can be visualized as a loop:

~~~mermaid
flowchart TD
    A["Value hypothesis"] --> B["Select the most essential slice"]
    B --> C["Build a small, quality Increment"]
    C --> D["Inspect product and workflow"]
    D --> E{"Do results support the hypothesis?"}
    E -->|Yes| F["Expand or pick the next problem"]
    E -->|Not yet or no| G["Change scope, solution, or approach"]
    F --> A
    G --> A
~~~

**Lean reduces the cost of a learning loop; empiricism determines whether that loop leads to better decisions.** Moving very fast without learning from users can produce lots of the wrong product. Gathering lots of data without finishing software and adapting decisions also fails to create commensurate value.

## 6. Five Scrum Values Enable Empiricism

Scrum has five values: **Commitment, Focus, Openness, Respect, Courage**. They are not merely cultural slogans; they increase the likelihood that the three pillars work in substance.

| Value | Observable Behavior | Connection to Scrum Foundations |
|---|---|---|
| **Commitment** | Jointly pursuing goals, clarifying quality, and proactively finishing work. | Keeps focus on Product Goal/Sprint Goal instead of defending a task list regardless of value. |
| **Focus** | Concentrating on the work needed to reach the current goal. | Reduces WIP and unnecessary context switching. |
| **Openness** | Sharing true progress, impediments, defects, and unknowns. | Creates transparency and trustworthy data for inspection. |
| **Respect** | Listening across capabilities and treating members as accountable professionals. | Supports collaboration, reduces blame, and enables learning. |
| **Courage** | Daring to raise risks, challenge old solutions, and run controlled experiments. | Helps the team adapt when evidence contradicts expectations. |

For example, if an experiment shows that a newly built feature has not helped more learners return, the team needs **openness** to report it, **courage** to reconsider the idea, and **focus** on outcomes instead of clinging to the plan to prove they were right.

When the values erode, a team may report only good news in the Daily Scrum, hide bugs before the Sprint Review, or turn the Retrospective into personal blame. The events still happen, but learning capacity is restricted.

## 7. Scrum Team Accountabilities Support Transparency and Adaptation

The Scrum Team consists of **Product Owner, Scrum Master, and Developers**. These are **accountabilities** within one self-managing, cross-functional team; they should not be interpreted as three departments handing off work sequentially.

| Accountability | Focus | How It Supports Empiricism and Lean |
|---|---|---|
| **Product Owner** | Maximizing product value and effective Product Backlog management. | Clarifies Product Goal, prioritizes by feedback and value, explains pivots, avoids investing in low-need features. |
| **Developers** | Creating aspects of a usable Increment each Sprint, planning and adapting work toward the Sprint Goal, ensuring quality. | Checks technical reality, collaborates to finish, surfaces blockers early, and provides quality evidence. |
| **Scrum Master** | Establishing Scrum per the Scrum Guide and accountability for the Scrum Team's effectiveness. | Supports events that genuinely inspect and adapt, helps team and organization remove impediments, nurtures transparency. |

The Product Owner is not the only person allowed to ask questions about value; Developers also need to understand users, and everyone must care about quality. The Scrum Master is not a meeting secretary or a manager assigning daily tasks. Communication across accountabilities serves one **Scrum Team jointly responsible for creating a valuable Increment**.

### 7.1. Self-Management Does Not Mean Lack of Commitment

**Self-management** allows the Scrum Team to internally decide who does what, when, and how within agreed accountabilities, goals, and constraints. The team does not wait for an outsider to assign each task, yet it must still keep results, quality, and progress toward goals transparent.

A well-functioning self-managing team can say: “With this new information, the planned scope exceeds capacity; we propose preserving the Sprint Goal by reordering or dropping lower-priority items.” That is responsible adaptation, not shirking delivery responsibility.

## 8. Artifacts and Commitments: Making Reality Inspectable

Scrum defines three artifacts, each with a corresponding commitment to increase transparency and focus inspection.

| Artifact | Core Content | Associated Commitment | What the Team Can Inspect |
|---|---|---|---|
| **Product Backlog** | Ordered, continuously refined list of what is needed to improve the product. | **Product Goal** | Is prioritized work still moving toward the product goal and desired value? |
| **Sprint Backlog** | Sprint Goal, selected Product Backlog Items, and plan to deliver the Increment. | **Sprint Goal** | Is the team progressing toward the Sprint objective; how should today's plan adapt? |
| **Increment** | Concrete, usable product stepping stone integrated with existing parts. | **Definition of Done** | Is the work truly complete against the shared quality standard? |

### 8.1. The Product Backlog Is Not an Immutable Scope Contract

The Product Backlog is **emergent** — it evolves and is refined as the team learns more about the product and context. Putting a request into the backlog does not mean it is guaranteed to be built.

For instance, after observing learners use “Resume learning,” the Product Owner may move progress-sync improvements higher than an unvalidated achievement-badge system. That is value-based adaptation, not a planning failure.

### 8.2. The Sprint Goal Creates Focus When Work Changes

The Sprint Goal is the single objective for the Sprint. It gives Developers flexibility regarding the **exact work needed** while pursuing one unified outcome.

Suppose the Sprint Goal is “Learners can reliably resume an unfinished lesson.” The team plans a resume button, progress sync, and completion notice. If synchronization proves harder than expected, the team can renegotiate scope with the Product Owner to protect the core goal. Working overtime by default or treating an immutable task list as more important than the Sprint Goal should be avoided.

Scrum does not encourage arbitrary changes that endanger the Sprint Goal during a Sprint. As more is learned, scope may be clarified and renegotiated with the Product Owner; quality does not decrease to keep a schedule.

### 8.3. Definition of Done Prevents “Done on Paper”

The **Definition of Done (DoD)** is a formal description of the state of the Increment when it meets the quality measures required for the product. If a Product Backlog Item does not meet the DoD, it cannot be considered part of a completed Increment.

For the resume-lesson flow, DoD may cover integration tests, progress consistency, access control, critical defect checks, deployability, and appropriate operational documentation. Story-specific acceptance criteria (e.g., “opens the exact in-progress lesson”) supplement DoD but do not replace shared quality standards.

**Do not weaken DoD to make the board show more Done items.** That creates false transparency and pushes defects downstream, contradicting both empiricism and lean thinking.

## 9. Scrum Events Create the Rhythm of Inspection and Adaptation

Scrum has the **Sprint** as a container for all other events: Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective. A Sprint has a fixed length of one month or less; a new Sprint starts immediately after the previous one concludes. Events provide formal opportunities to inspect and adapt, yet they **do not forbid the team from discussing or solving issues as soon as they arise**.

| Event | Inspection Focus | Adaptation Capability |
|---|---|---|
| **Sprint** | Progress toward the Product Goal through a short, focused cadence. | Build one or more usable Increments; manage risk within a bounded timeframe. |
| **Sprint Planning** | Current value and priorities, capacity, past Sprint results, technical conditions. | Align on **why the Sprint is valuable**, select **what to do**, and plan **how to do it**. |
| **Daily Scrum** | Progress toward the **Sprint Goal** and Developers' ability to finish the plan. | Developers adapt the Sprint Backlog / daily work plan. |
| **Sprint Review** | Sprint outcomes and changing context with stakeholders. | Collaboratively evaluate the Increment, discuss next steps, and adjust the Product Backlog. |
| **Sprint Retrospective** | Individuals, interactions, processes, tools, and quality in the past Sprint. | Select practical improvements to increase effectiveness and quality. |

### 9.1. Sprint Planning: Bringing Assumptions to Light

In Sprint Planning, the Product Owner ensures attendees are prepared to discuss the most important Product Backlog Items and how they map to the Product Goal. The entire Scrum Team collaborates on why this Sprint is valuable. Developers select items and plan execution based on capacity, past performance, and the Definition of Done.

**Example:** instead of accepting a goal to “complete six stories,” the team agrees on “learners can find their current lesson and resume from their saved position.” The goal helps the team choose scope, weigh dependencies, and inspect whether completion actually yields useful software.

### 9.2. Daily Scrum: Inspecting Toward the Goal, Not Reading Status Reports to Management

The Daily Scrum is a **15-minute event for the Developers** on each working day of the Sprint. It inspects progress toward the Sprint Goal and adapts the Sprint Backlog/upcoming plan.

There is no rule forcing everyone to answer the three questions “what I did yesterday, what I'll do today, what's blocking me.” Those questions can help, but if turned into individual status reports for the Scrum Master or managers, the team easily misses what matters: **how to coordinate to achieve the goal**.

For example, when tests detect that learning progress fails to sync between mobile and desktop, Developers can team up to fix that risk instead of each person starting a separate new story.

### 9.3. Sprint Review: Examining the Product, Market Reality, and Priorities

The Sprint Review is a **working session to inspect the outcome of the Sprint and determine future adaptations**. Demonstrating features can support the discussion, but it is not merely a slide presentation for stakeholders.

The team can discuss together:

- What new usage capabilities has the finished Increment created?
- How did users respond; what remains unverified?
- Has business context, regulation, or user behavior changed?
- Is the Product Goal still appropriate; how should the backlog order change?

**The Sprint Review is not a mandatory approval gate before release.** A qualifying Increment may be delivered to stakeholders before the Sprint ends. Releasing should follow product risk and operational readiness, rather than being forced to wait for the Review strictly out of ritual.

### 9.4. Sprint Retrospective: Applying Lean to the Work System Itself

The Retrospective helps the Scrum Team inspect how interactions, processes, tools, and Definition of Done performed, and select changes that raise quality and effectiveness.

Example:

> “Three stories were blocked at integration testing because test data wasn't ready; next Sprint, the team will prepare test data and run API tests earlier while reducing the number of open stories.”

That is a **concrete improvement experiment**. The team should inspect in the next cycle whether wait time dropped and quality held. If the Retrospective only produces a list of ideas nobody acts on, the team has inspection with little adaptation.

### 9.5. Sprint Learning Loop Diagram

~~~mermaid
flowchart TD
    A["Product Goal and Product Backlog"] --> B["Sprint Planning: Sprint Goal, scope, plan"]
    B --> C["Developers create Increment; inspect quality continuously"]
    C --> D["Daily Scrum: inspect and adapt plan"]
    D --> C
    C --> E["Sprint Review: inspect outcome and context"]
    E --> F["Product Backlog adjusted"]
    C --> G["Sprint Retrospective: improve way of working"]
    G --> H["Improvements integrated into workflow"]
    F --> A
    H --> B
~~~

The diagram simplifies the feedback loops: in reality, talking with users, testing, and adapting can happen **at any time during the Sprint** when appropriate. The Sprint Review happens near the end; the Retrospective concludes the Sprint.

## 10. End-to-End Example: Improving the Return-to-Learning Experience

**The scenario and figures below are entirely hypothetical, used solely to illustrate practicing Scrum with empiricism and Lean.**

### 10.1. Problem and Initial Hypothesis

A coding-platform team wants to increase the rate at which learners return to a course after their first visit. Initially, one proposal is to build an “AI personalized lesson recommendation system.”

The team has some observations from support feedback: learners have to navigate through the course catalog and manually find the lesson they were taking, and state between devices is sometimes inconsistent. The team **does not yet know** whether this is the main reason learners drop off.

Hypothesis to test:

> If learners clearly see their unfinished lesson and can resume from the right spot, they will return more conveniently and complete more study sessions.

The team chooses to test a small slice instead of committing to build the entire recommendation system. This is **lean** in scope selection and **empirical** in defining what needs to be learned.

### 10.2. Product Goal, Sprint Goal, and Backlog

Example Product Goal:

> Help learners stay on their learning path and return to in-progress content conveniently and reliably.

Possible Product Backlog Items:

| Item | Rationale and Value | Needs Validation |
|---|---|---|
| Display in-progress lesson on the course page | Reduces steps to find content. | Do users notice and use the resume entry point? |
| Safely save learning position per account | Learners resume on the same device. | Is position accurate after unexpected exit? |
| Sync progress across devices | Keeps experience consistent. | When two devices update close together, which rule wins? |
| Study reminder notifications | Might encourage returning, but can also annoy. | Do users want them and have frequency controls? |
| Recommend new courses | Potentially valuable later. | Do users currently lack suggestions or ability to resume old lessons? |

In the first Sprint, the team agrees on the **Sprint Goal**: “Learners can find and open their unfinished lesson on the same device.” Items not needed for the goal stay in the Product Backlog and are not treated as an immediate commitment.

### 10.3. Writing a User Story and Acceptance Criteria

Illustrative user story:

> As a learner taking a course, I want to see my most recent unfinished lesson so that I can resume without searching from the beginning.

Example acceptance criteria:

1. When opening a course page with existing progress, the learner sees the appropriate lesson to resume.
2. When selecting “Resume,” the learner is taken to the exact content they are authorized to access.
3. If there is no progress yet, the system provides a clear way to start learning without showing a fake position.
4. When progress fails to save, the UI does not give a false confirmation and handles it appropriately.
5. If the account lacks access rights to the lesson, the system does not leak restricted content.

Criteria must be further clarified by business, development, and testing against actual design and data. A well-templated story still needs **Conversation and Confirmation** before being considered complete.

### 10.4. Inspecting the Increment and Adapting

Once the Increment meets the Definition of Done, the team invites an appropriate group of users to try the feature and examines usage data.

| Hypothetical Signal | Before Change | After Limited Trial | Caution |
|---|---:|---:|---|
| Share of returning sessions opening the in-progress lesson | 31% | 44% | The two periods may differ in user mix or timing. |
| Share of started sessions completing a lesson | 38% | 41% | Small change; must inspect definitions and variance. |
| Feedback “couldn't find my current lesson” | Appeared often in support sample | Mentioned less in trial sample | Respondent counts may differ; do not over-generalize. |
| Cross-device progress sync bugs | Not yet thoroughly measured | Cases found during testing | Multi-device flow cannot yet be considered ready. |

These figures **do not prove causality**; the team must examine measurement quality, sample size, group differences, and concurrent factors.

Based on the results, the Product Owner can prioritize improving progress consistency ahead of advanced recommendations. Developers prepare required technical work and risk-based tests. The Scrum Master helps resolve workflow bottlenecks and ensures discussions enable inspect-and-adapt cycles.

### 10.5. Lean Improvement After the Sprint

The Retrospective notes two observations:

- Several items waited at integration testing during progress synchronization.
- Some members started new features while regression bugs in current work remained open.

The team tries **reducing WIP**, preparing integration test cases early, and helping one another finish before pulling new stories. In the next Sprint, the team inspects blocked item counts, cycle time, post-release defects, and Sprint Goal attainment. Improvements are kept or adjusted based on actual outcomes.

Through this scenario, Scrum does not merely help the team “ship a new button”; it creates a mechanism to **pick hypotheses, deliver Increments, learn from data, and improve the way of working**.

## 11. Measuring in Alignment with Empiricism and Lean Thinking

Metrics are useful when they help a team answer questions and make decisions. Story points, commit counts, hours worked, or “closed” story counts alone should not be used to conclude that value is rising.

### 11.1. Three Signal Groups to Observe Together

| Group | Examples | Supporting Question |
|---|---|---|
| **Value / outcome** | Learner continuation rate, task completion capability, user feedback. | Is the software solving the right problem? |
| **Workflow / flow** | WIP, cycle time, lead time, throughput, work item age. | At what level of waiting and variability does value move through the system? |
| **Quality and sustainability** | Regression bugs, incidents, rework, recovery time, sustained overload. | Can the team sustain safe delivery in upcoming Sprints? |

The signal groups complement one another. Rising throughput might result from splitting items smaller rather than delivering more value. A feature users like that frequently loses data cannot be considered sustainable success either.

### 11.2. Distinguishing Workflow Metrics

- **WIP:** number of items currently being worked on but not yet finished per team policy.
- **Cycle time:** time from when work begins on an item until it finishes by definition.
- **Lead time:** can be measured from when a request is received/committed until completion; the team must record both endpoints clearly.
- **Throughput:** number of items completed within a time period.
- **Work item age:** how long an open item has been in the workflow.

For example, if WIP rises from 5 to 12 and median cycle time lengthens while throughput stays nearly flat, the team may be starting more work than it can finish. That is a **signal to investigate**, not sufficient proof to blame any individual.

### 11.3. Measuring Outcomes and Guardrails

To evaluate “Resume learning,” a team might define:

~~~text
Lesson resume rate (%)
  = Returning sessions that open a valid unfinished lesson
    / Returning sessions with an unfinished lesson
    × 100
~~~

Before using it, clarify:

- **Unit:** per session, user, or course?
- **Baseline** and observation window: did pre-change data use the same definition?
- **Segments:** new learners, returning learners, device types, or course groups.
- **Guardrails:** progress-loss bugs, wrong lesson displayed, unauthorized access, slow experience.
- **Data limitations:** are events under-collected or misclassified?

If button clicks rise while progress-loss bugs also rise, the team must revisit the solution. **Empiricism includes unfavorable evidence**, not cherry-picking flattering numbers to present.

### 11.4. The Limited Role of Velocity

Some teams use **velocity** as forecasting support within their own context, but Scrum does not require velocity or story points. Story points have no standardized unit across teams; using them to rank members, compare teams, or pressure higher point totals creates incentives to distort estimates.

A team that boosts velocity by skipping tests so more items reach “Done” is eroding transparency and quality. Prioritize usable product, outcomes, and adaptability over time.

## 12. Common Misconceptions About Scrum, Empiricism, and Lean

| Misconception | Why It Is Incorrect | Better Understanding or Practice |
|---|---|---|
| “Agile/Scrum doesn't need planning.” | Without a plan, there are no goals or hypotheses to inspect. | Plan with current information and adapt based on evidence. |
| “Empiricism means just winging it.” | Aimless trial and error rarely produces reliable knowledge. | State questions, hypotheses, measures, and decision criteria. |
| “Transparency means publishing everyone's hourly work.” | Creates pressure and hides real problems. | Make goals, quality, progress, risks, and product state transparent. |
| “Daily Scrum is reporting to the Scrum Master.” | Loses Developers' inspect-and-adapt purpose. | Developers use 15 minutes to coordinate toward the Sprint Goal. |
| “Review is just for the Product Owner to approve features.” | Shrinks feedback into a formal sign-off check. | Inspect Increment and context; collaborate to adapt the backlog. |
| “Retro is for listing each person's mistakes.” | Reduces openness; hides systemic issues. | Jointly examine processes, tools, interactions, and try concrete improvements. |
| “Lean means going faster by skipping tests.” | Defects and rework can spike, lowering long-term value. | Remove real waste while preserving and improving integrated quality. |
| “Scrum mandates WIP limits and a Kanban board.” | Scrum prescribes neither tools nor fixed WIP limits. | Can combine Kanban practices if they help manage flow. |
| “You must wait for Sprint Review to release.” | Review is not a mandatory release gate. | A qualifying Increment may be delivered prior to Review. |
| “Code complete means the Increment is Done.” | May not meet shared quality standards. | Count complete only when meeting Definition of Done. |
| “The Sprint Goal is an immutable list of stories.” | The goal and planned work are two different things. | Renegotiate scope when needed while protecting the Sprint Goal. |
| “Increasing story points means increasing value.” | Estimation points do not directly measure user experience. | Combine outcomes, flow, quality, and actual feedback. |
| “No changes in a Sprint because Sprints are fixed.” | Sprints are fixed in length, not in every scope detail. | Adapt responsibly without endangering the Sprint Goal or lowering quality. |

## 13. How to Run a High-Quality Scrum Learning Loop

A team can use the following practical sequence during its first few Sprints; this is a **suggested learning structure**, not a set of mandatory extra Scrum events.

### Step 1 — Pick a Meaningful Problem

Clarify the user group, the job they want to accomplish, and the value needed. Record **assumptions** separately from **evidence**. Avoid starting by committing to a technology or an unsubstantiated feature list.

### Step 2 — State the Product Goal and Order the Product Backlog

The Product Owner helps the team understand the long-term objective, priority rationale, and risks to resolve. The Product Backlog may contain features, experiments, defects, and needed technical work; Scrum does not require every item to follow the user story template.

### Step 3 — Craft a Sprint Goal and Select a Small, Completable Slice

In Sprint Planning, the team plans based on real capacity, quality standards, dependencies, and observed results. If a story is too large, split it into pieces that can be verified or deliver value.

### Step 4 — Build the Increment and Inspect Continuously

Developers collaborate, integrate, and test early. The Daily Scrum inspects progress toward the Sprint Goal; necessary technical or business discussions can happen right outside the event.

### Step 5 — Evaluate Outcomes with Stakeholders

In the Sprint Review, observe the Increment and new business conditions, discussing usage data or appropriate experiments. Do not treat having demoed a feature as sole proof that the outcome is achieved.

### Step 6 — Improve How the Team Works

In the Retrospective, select one or two testable changes: reduce WIP, prepare test data, clarify acceptance criteria, integrate more often. Agree on how to tell whether they helped.

### Step 7 — Repeat with New Evidence

Adjust the Product Backlog, forecasting approach, or technical practices based on what was learned. If a hypothesis is not supported, change the solution or goal when justified; do not defend an old decision merely because effort was already invested.

## 14. Self-Check on How Your Team Uses Scrum

The team can use these questions for discussion:

- [ ] Do we distinguish **hypotheses, observed data, and conclusions**?
- [ ] Are the Product Goal and Sprint Goal understood the same way by everyone?
- [ ] Does the backlog reflect new information and priorities, or simply preserve an old plan?
- [ ] Is the Definition of Done clear enough to distinguish written code from a usable Increment?
- [ ] Does the Daily Scrum help Developers adapt their plan toward the Sprint Goal?
- [ ] Does the Sprint Review genuinely create discussion about outcomes and next product direction?
- [ ] Does the Retrospective lead to improvements that are tried and re-inspected?
- [ ] Is there excessive open work, wait time, and context switching?
- [ ] Do quality practices help us get feedback and fix defects early?
- [ ] Do we observe user outcomes alongside flow metrics and quality?
- [ ] Is it safe for anyone to raise risks, mistakes, and evidence contradicting expectations?
- [ ] When information changes, does the team actually change priorities or ways of working?

If many answers are “no,” the team should choose one high-impact problem, test a small change, and observe the results. **Adding more ceremonies without increasing transparency or adaptability rarely solves root causes.**

## 15. Conclusion

**Empiricism** enables Scrum teams to make decisions from experience and observed reality; **lean thinking** focuses on value, reduces waste, and lowers the cost of feedback loops. The three pillars — **Transparency, Inspection, Adaptation** — connect these two foundations to daily work.

The Scrum Team uses the five Scrum values, three artifacts with their commitments, and the Sprint cadence to clarify goals, build quality Increments, inspect reality, and adapt. Practices such as slicing by value, early integration, automated testing, limiting WIP when appropriate, and measuring outcomes can boost effectiveness; they do not replace the essence of Scrum or become a rigid formula for every team.

The core point is not **sticking to the plan at all costs** or **closing the most stories**. It is building **useful software, learning early from real results, and continuously improving how value is created** — disciplined enough to measure progress and flexible enough to pivot when evidence changes.
