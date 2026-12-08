# Assessing Current Problems Before Choosing How to Change

## 1. Do Not Start an Agile Transformation by Choosing a Framework

A company operating an online learning platform notices that every time a feature is added, the development team takes many weeks from the moment the Product Owner states the need until learners can actually use it. Leadership proposes: “We will do an Agile transformation; starting next month every team must run two-week Sprints, hold a Daily Scrum, and track velocity.”

However, the engineering team presents a different picture:

- User stories are sometimes started before enrollment rules are confirmed.
- Completed software has to wait for approvals and a shared testing environment.
- Changes to learning access permissions are hard to verify automatically, so defects are detected late.
- The Product Owner receives requests from many stakeholders without a stable priority order.
- Some teams already release small increments every day; other teams have to wait on vendor APIs.

If a Sprint cadence is imposed on every team without investigating those causes, the organization may simply **rename its meetings and board columns**, while learners still wait a long time and defects still escape into production.

**Current-state assessment before an Agile transformation** is the process of gathering and cross-checking evidence to understand **how the value stream currently operates, what problems are worth solving, what factors contribute to those problems, and what conditions constrain the ability to change**. Its output is not a list of practices that are “not Agile enough,” but **evidence-based improvement decisions**.

In the **AGILE_DEVELOPMENT** module, the goal is to apply Agile values to adapt through early feedback, deliver Increments iteratively, and continuously improve. User stories, backlogs, Scrum, Kanban, XP, and workflow metrics are **means**; choosing those means must stem from **the product and delivery system problems that need to be solved**.

> **Core principle:** Do not ask first “Should we adopt Scrum or Kanban?” Ask “Where are users waiting for value, why is quality at risk, which decisions arrive late, and what is a small verifiable change?”

## 2. Distinguishing Agile Transformation, Practice Adoption, and Outcome Improvement

**Agile transformation** usually refers to changes in how an organization directs products, works, delegates authority, collaborates, operates technically, and learns in order to increase its ability to create value under uncertainty. It is not a title achieved after a training course or after renaming job titles.

| Dimension | Example activities | What to examine |
| --- | --- | --- |
| **Adopting ceremonies** | Holding Daily Scrum, Sprint Planning, Retrospective | Do these events enable transparency, inspection, and adaptation? |
| **Changing organizational structure** | Forming cross-functional product teams | Does the team have sufficient capability to deliver value and appropriate decision rights? |
| **Changing delivery** | Integrating frequently, slicing small, experimenting early | Do lead time, defects, and release capability improve? |
| **Changing governance** | Empowering within guardrails for data, budget, and quality | Are decisions faster while remaining safe? |
| **Changing product mindset** | Using outcome hypotheses, user feedback, backlog adaptation | Does the team build fewer things that create no value? |
| **Continuous improvement** | Trying a WIP policy or adding contract tests | Is there evidence that real problems decrease and quality is preserved? |

A team may already be working adaptively without using the Scrum label. Conversely, a team that holds every Scrum event while still waiting through three levels of approval for every small change may not have addressed its **most critical bottleneck**.

### Avoid Making “Becoming Agile” a Vague Outcome

“Achieving 90% Agile maturity” does not itself describe learner value or product capability. If an assessment model is used, it must explain **what it evaluates and why that relates to the problem**. Do not treat checklist scores as objective truth about organizational effectiveness.

A clearer goal might be: **reducing the time from an accepted need to when learners can use it, without increasing authorization defects and without burning out the team**.

## 3. From Symptoms to Mechanisms and Causal Hypotheses

The first thing heard in an assessment interview is usually a **symptom**. Do not turn the first statement into a “root cause” and immediately buy tools or reorganize the company.

| Symptom | Possible contributing mechanisms | Evidence to verify |
| --- | --- | --- |
| “Delivery is always slow” | Too much WIP, API dependencies, sequential approvals, late requirement changes | Timestamps across steps, blockers, decision logs |
| “Developers estimate inaccurately” | Work too large, unclear scope, test queues, or priority churn | Scope variance, cycle-time distribution, rework demand |
| “QA finds bugs too late” | Missing business examples, lack of multi-layer tests, unstable environments | Defect history, CI, acceptance criteria, test data |
| “The PO keeps changing their mind” | Unvalidated learner needs, multiple stakeholders competing for authority, vague priorities | Product Goal, request sources, backlog decisions, feedback |
| “Daily Scrum wastes time” | Meeting turned into individual status reporting, board does not reflect reality | Observing meeting purpose, whether blockers get removed |
| “Teams rarely collaborate” | Unclear decision rights, local goals, missing API contracts | Decision log, cross-team dependencies and wait time |
| “People are afraid to report bugs” | Punishment, KPI-based ranking, lack of feedback channels | Psychological safety interviews, near misses, incident handling |

### Three Layers to Distinguish

1. **Observable event:** a story waits four days for review.
2. **Plausible mechanism:** reviewers have too much work in progress; the change is too large to review easily.
3. **Systemic condition:** a policy of assigning multiple PBIs in parallel, no review prioritization rules, and unidentified cross-team dependencies.

A condition at layer three remains a **hypothesis** until cross-checked against data, the people doing the work, and concrete examples.

### Do Not Automatically Blame Individuals

Someone who does not respond immediately to a pull request may be handling a production incident, lacking environment permissions, or overloaded with work. Saying “the reviewer lacks accountability” helps far less in choosing a change than saying “the review queue has no WIP limit and no backup reviewer when the primary reviewer is on incident duty.”

## 4. Defining the Purpose and Scope of the Current-State Assessment

Before conducting interviews or building dashboards, state **the decision the assessment will support**. An open-ended assessment easily becomes a massive consulting project that produces no actual change.

### A Sample Scope Statement

~~~text
Problem to understand:
  Learners wait too long from the time an improvement request is accepted
  until they can actually use it.

Scope:
  The delivery flow of standard user stories for the learning experience
  from request intake to availability for the target cohort.

Out of initial scope:
  The entire accounting system, recruiting operations, all incident types.

People to involve:
  Product Owner, Developers, testers, operations, learner support,
  stakeholder representatives, and people with authority over data constraints.

Decision question:
  Is the biggest bottleneck in clarifying needs, WIP, testing,
  coordination, release, or organizational constraints?

Evidence needed:
  Value stream map, sample of real work items, flow timing data,
  defects/quality, and feedback from both builders and learners.

Expected outcomes:
  A small set of prioritized hypotheses, risks, small experiments, and review milestones.
~~~

### Keep Scope Small Enough to Be Actionable

Do not start by declaring “a six-month assessment of every department and every process” if the priority problem is **waiting time for learning access verification**. Choose **one sufficiently representative value stream**, learn what works, and expand with evidence.

### Do Not Collect What Is Unnecessary

It is not necessary to read entire personal chat histories, score individual Developers, or pull real user records. Prioritize **authorized work records, aggregated data, meeting observations, and scoped interviews**.

## 5. Start from the Value Recipient and Actual Needs

If you only ask departments about internal efficiency, the team may overlook **who is waiting and what outcome they care about**.

### Discovery Questions

- Which users are affected: learners, instructors, course administrators, or support staff?
- What **journey** are they trying to complete, and at what point?
- Which issues matter to them: unable to find a lesson, unable to log in, confusing enrollment status, or slow feedback?
- What evidence exists regarding prevalence and impact?
- Is the organization making decisions based on early feedback or only feedback after a major release?
- If delivery becomes faster but the journey still has wrong permissions or poor usability, is that outcome acceptable?

### Example of Clarifying the Need

A stakeholder suggests “add an AI next-lesson recommendation button,” but learner interviews show many people simply need to **open the exact unfinished lesson**. The team can frame the **product opportunity** as “reduce how often learners have to hunt for their lesson,” rather than assuming the project must use AI.

This prevents another form of superficial transformation: a Scrum Team delivering many small Increments that **all serve an unvalidated assumption**.

### Distinguishing Need, Solution, and Outcome

| Layer | Example | What needs verification |
| --- | --- | --- |
| **Need / context** | Returning learners after several days cannot remember the next lesson | Interviews, journey observation, support feedback |
| **Solution hypothesis** | A “Continue learning” button might help | Scoped experiment, acceptance criteria |
| **Output** | API and UI delivered, meeting DoD | Technical and acceptance testing |
| **Outcome** | Eligible learners open the right lesson faster | Defined behavioral data, user feedback |
| **Guardrail** | Non-ACTIVE users must not view restricted content | Security/API tests, operations, error handling |

When assessing current state, measure both **the value delivery flow and the ability to tell whether value actually appeared**.

## 6. Choosing the Unit of Analysis: End-to-End Value Stream

An organization often divides work by department: product, UX, backend, frontend, QA, security, operations. But learners only care about **a working feature**. Therefore, examine the **value stream** cutting across teams.

### Illustrative Current-State Diagram

~~~mermaid
flowchart LR
    A["Learner feedback"] --> B["Intake / triage"]
    B --> C["Clarifying needs"]
    C --> D["Waiting for priority decision"]
    D --> E["Design and development"]
    E --> F["Review / integration"]
    F --> G["Testing and fixing"]
    G --> H["Waiting for release / approval"]
    H --> I["Available to learners"]
    I --> J["Measure results / gather feedback"]
    G -. "Missing requirements" .-> C
    F -. "Unaligned contract" .-> E
~~~

This is a **process hypothesis to verify**, not a diagram copied from an SOP. Follow **a few real user stories** to see which steps they passed through, how many times they looped back, whose decision they waited on, and what blocked them.

### Boundaries to Specify Clearly

- **Start point:** request submitted, validly accepted into intake, committed, or work started?
- **End point:** code complete, Definition of Done met, deployed to production, or target learners can use it?
- **Unit of work:** user story, PBI, bug, incident, or technical task?
- **User group:** everyone or a cohort behind a feature flag?
- **Observation window:** how many weeks of data, any holidays, special incidents, or cohort launches?

If boundaries are unclear, debates over “are we fast or slow” lack a solid basis.

### Do Not Treat Technical Tasks as Full Value

A UI task marked Done in two days does not mean learners can use the journey if the API and permission checks have not met DoD. End-to-end assessment should tie to **user-meaningful slices**, not just per-department task counts.

## 7. Value Stream Mapping: Looking at Both Touch Time and Wait Time

**Value Stream Mapping (VSM)** helps visualize value-creating steps, handoffs, and waiting. Do not just draw an idealized diagram on paper; use timestamps, ticket histories, conversations with people doing the work, and concrete examples.

### An Illustrative Timing Table

Suppose a team tracks a flow from **request accepted to available**, measured in **calendar days**. For illustration, the intervals below are **non-overlapping** and sum to a single journey:

| Work segment | Active work time | Wait time | Total time |
| --- | ---: | ---: | ---: |
| Intake and initial clarification | 0.5 days | 1.5 days | 2 days |
| Refinement and business confirmation | 1 day | 2 days | 3 days |
| Waiting for priority / execution capacity | 0 days | 5 days | 5 days |
| Development | 2 days | 2 days | 4 days |
| Review and integration testing | 1.5 days | 4.5 days | 6 days |
| Waiting for release and cohort enablement | 0.5 days | 2.5 days | 3 days |
| **Total** | **5.5 days** | **17.5 days** | **23 days** |

~~~text
Illustrative total lead time = 23 calendar days
Total active work time = 5.5 days
Total wait time = 17.5 days
Wait time share = 17.5 / 23 × 100% ≈ 76.1%
~~~

**76.1% does not mean all wait time is waste or can be eliminated.** Some safety approvals or mandatory checks carry value. Ask **why waiting occurs, whether it can happen earlier/in parallel/standardized, and what risk shortening it would introduce**.

### Why Not Optimize Coding First?

Cutting development time from two days to one day helps less than addressing a multi-day review queue if that queue is the main bottleneck. Yet do not assume a long queue is the reviewer's fault: PRs may be too large, environments unstable, or prioritization policies missing.

### Ask the People Directly Doing the Work

A data chart might say “Review: 6 days,” while practitioners know that includes **three days waiting for an environment, one day waiting for business confirmation, and two days of technical handling**. Combining **quantitative data and real stories** helps select the right intervention.

## 8. Measuring Lead Time, Cycle Time, WIP, and Work Item Age Within Proper Scope

Agile transformations often use flow metrics, but **metrics do not self-diagnose causes**. Every measurement needs a definition and must be read in context.

| Metric | One possible definition | Question it answers |
| --- | --- | --- |
| **Request lead time** | Valid request accepted → availability to target users | How long does the requester wait? |
| **Commitment lead time** | Team accepts for execution → outcome delivered | After commitment, how long does the system take? |
| **Cycle time** | Execution started → clearly defined Done | How fast does started work reach completion? |
| **Work item age** | Started per chosen boundary → current time, for unfinished items | Which items are aging and at risk of stalling? |
| **WIP** | Number of items within the defined work-in-progress boundary | Is the system starting too much work at once? |
| **Throughput** | Number of items completed per definition per period | How many items is the system finishing? |
| **Blocked time** | Total wait time due to recorded blocking conditions | Which dependencies cause notable waiting? |
| **Flow distribution / P85** | Time distribution of completed items of the same type | Is there a long tail; how reliable is service time? |

### Example of Reading Distribution Instead of Only Average

Twelve user stories of the same type have times from **commitment to availability** in calendar days:

~~~text
4, 5, 6, 7, 7, 9, 11, 12, 14, 17, 21, 32

Sum = 145 days
Mean = 145 / 12 ≈ 12.1 days
Median = (9 + 11) / 2 = 10 days
P85 by nearest-rank:
  ceil(0.85 × 12) = 11
  11th observation = 21 days
~~~

One story taking **32 days** pulls the mean above the median. Do not claim “a new story will definitely finish in 12 days.” Twelve samples are still too small for a reliable forecast, especially when work types and requirements change.

### Do Not Ignore Stalled Items

If a dashboard only counts stories marked Done, stories stuck in Review/Test for three weeks **do not appear in the completed cycle time chart**. Inspect **Work Item Age** of open work and undecided requests.

### Use Little's Law Only When Boundaries Are Consistent

~~~text
Average WIP ≈ Average throughput × Average time in system
~~~

For example, in a stable flow with an average WIP of 9 items and throughput of 3 items/week, the average time **within that exact flow** is approximately 3 weeks. You must not take WIP from **In Progress to Done** and claim you measured the time from **when a learner submits a request to production**.

Flow metrics must be viewed alongside **quality, demand, and capacity**, never used to rank individual Developers or inflate velocity by increasing story points.

## 9. Assessing Quality and Technical Feedback Capability

An organization can move PBIs to Done quickly while permissions, data integrity, and recoverability remain unreliable. Therefore, **diagnosing safe delivery capability** is part of current-state assessment.

### Questions by Layer

| Layer | Question | Suggested evidence |
| --- | --- | --- |
| **Business** | Do acceptance criteria cover happy paths, negative cases, and edge cases? | User stories, Three Amigos examples, bugs from misunderstanding |
| **Unit / component** | Are pure rules verified quickly and reliably? | Test suites, local feedback, regression defects |
| **Contract / API** | Does changing one side break other consumers? | Contract tests, versioning, compatibility incidents |
| **Integration / data** | Are transactions, concurrency, and migrations protected? | Integration tests, data defects, rollback scenarios |
| **Security / privacy** | Are permissions enforced server-side and data properly scoped? | API/security tests, policies, risk reviews |
| **CI/CD** | Can changes be integrated frequently with early red-test signals? | CI latency, flakiness, fix time, release logs |
| **Observability** | Does production surface technical and business failures? | Logs/metrics/traces, incidents, support |
| **DoD and release** | Does Done mean a usable Increment or just code complete? | DoD policy, release status, quality evidence |

### Count Defects Carefully

A single incident can generate many support reports; many reports do not necessarily mean many **unique defects**. An increase in production bug counts sometimes reflects **better detection** after improving telemetry. Therefore, examine severity, affected users, detection/recovery time, and counting definitions.

### Quality Is Not “QA's Final Step”

If access permissions are only checked manually before release, adding another QA role at the end of the chain rarely fixes the cause. A better option may be clarifying rules early and automating API/security tests right in CI. Still, examine **actual risk** before selecting a technique.

### Do Not Set Mechanical Coverage Targets

100% line coverage does not guarantee tests catch two concurrent enrollment requests creating duplicate records, or an unauthorized user viewing another person's data. Assessment should identify **untested critical invariants**, not just the percentage of executed lines.

## 10. Assessing Discovery, User Stories, and Product Decision-Making

Many organizations focus on improving delivery without checking **whether we are choosing the right problems to solve**.

### Questions to Observe

- Does the Product Goal clarify **the value and future state of the product**?
- Does the Product Backlog have one transparent order, or does each stakeholder push separate work?
- How are learners, instructors, and support involved in feedback?
- Do user stories have enough examples so business stakeholders and Developers share the same understanding of behavior?
- Are large ideas sliced into **vertical value slices that enable learning**?
- Are **discovery** (what is worth building) and **delivery** (building and verifying) distinguished while staying connected?
- When a hypothesis proves wrong, can the Product Owner and team reorder the backlog?

### Example of Misunderstanding Slowing Delivery

A story states: “As a learner, I want to enroll quickly.” Developers interpret that as granting learning access immediately upon clicking the button. The Product Owner assumes courses requiring approval must stay in **PENDING** until an authorized reviewer confirms **ACTIVE**.

Without early clarification, the team may build a complete flow with the wrong business behavior. Current-state assessment must examine **when questions are discovered, who has authority to answer, and decision wait time**, not only coding estimates.

### A Few Acceptance Examples for Diagnosis

~~~gherkin
Feature: Course enrollment requiring approval

  Scenario: Learner submits an enrollment request
    Given a logged-in learner and a course requiring approval
    When the learner submits a valid enrollment request
    Then the system records the status as PENDING
    And does not grant access to restricted content

  Scenario: Approved learner gains learning access
    Given a learner with an ACTIVE enrollment meeting access conditions
    When the learner requests to open an allowed lesson
    Then the system serves the content per policy

  Scenario: Unapproved learner attempts direct access
    Given a learner with a PENDING enrollment
    When the learner sends an API request to open a restricted lesson
    Then the system denies content access
~~~

These scenarios are **examples only**, requiring business confirmation. They illustrate that part of “slow delivery” may stem from **missing examples and decision authority**, not missing Scrum events.

## 11. Organizational Assessment: Decision Rights, Dependencies, and Governance

Team autonomy must go hand in hand with **goals, boundaries, and accountability**. If everything requires permission, value delivery slows down. If teams bypass safety and contracts on their own, risk rises.

### Decision Rights Map

| Decision type | Diagnostic questions |
| --- | --- |
| **Product Backlog order** | Who has final say? Are multiple authorities issuing competing orders? |
| **Slicing and technical implementation** | How self-managing are Developers within DoD and quality boundaries? |
| **Business rules** | Who confirms PENDING/ACTIVE, lesson completion, or instructor permissions? |
| **Cross-team contracts** | Who can change APIs, and how are consumers notified in advance? |
| **Security and data** | What is mandatory, and who has authority to review exceptions? |
| **Budget and external procurement** | What spending limits are delegated, and what requires financial authority? |
| **Release and recovery** | Who can toggle flags, halt rollouts, roll back, or handle incidents? |
| **Process improvement** | Within what limits can the team adjust WIP, review practices, and technical standards? |

### Look for Implicit Policies

A documented process might state **“Developers make technical decisions,”** yet in practice every PR waits for a manager's approval. Or a Product Owner is named on the backlog while stakeholders send tasks directly to individual Developers. Inspect **actual work and actual decision behavior**, not just org charts.

### Do Not Assume Every Approval Step Is Waste

Access control, personal data protection, financial controls, and contractual obligations can be **mandatory constraints**. The diagnostic question is which controls are necessary, which are redundant, whether automated checks or risk-based reviews can be used, and whether a clear escalation path exists.

Do not draw legal conclusions from a single workshop. When the assessment scope touches data policy or external obligations, consult **people with the appropriate authority and expertise**.

## 12. Collaboration Capability and Psychological Safety Are Part of the Current State

Flow measurement systems can see wait times; they struggle to see **why people who hold information stay silent**.

### What to Observe

- Can a newcomer ask **“I don't understand yet”** without being belittled?
- Can a tester report an authorization bug right before release without being blamed for blocking progress?
- Do people in other time zones have time to give input before key decisions are finalized?
- Can Developers challenge a senior person's design using evidence?
- Do Retrospectives produce actionable experiments or only reports for management?
- Do people hitting blockers have a clear help channel and an appropriate decision maker?
- Do stakeholders share **the same definitions of Ready, Done, severity, and priority**?

### Combine Multiple Collection Methods

You can use 1:1 interviews, meeting observation, voluntary surveys, and small-group discussions. However, **never promise absolute anonymity** inside a team of a few people; nor share overly granular survey breakdowns that allow members to be identified.

### Survey Data Is Not Individual Diagnosis

A prompt such as “I can raise user-impacting risks without being humiliated” can signal collaboration climate. Never use results to score **“employee A lacks an Agile mindset.”** If harassment, retaliation, or serious violations are uncovered, use proper channels rather than forcing affected individuals to share details publicly in a Retrospective.

## 13. How to Gather Data Without Distorting the Picture

Do not rely on **a single dashboard**, nor interview only managers. A practical approach is **triangulation (cross-checking multiple independent sources)**.

### Three Complementary Evidence Sources

1. **Work artifacts:** timestamps, PBI statuses, scope changes, PRs, CI, releases, incidents.
2. **Actual participants:** Product Owner, Developers, testers, operations, support, stakeholders, and learners where appropriate.
3. **Direct observation / tracing a specific case:** watching how one user story moves through handoffs, reviews, and release events.

| Source | Benefits | Limitations |
| --- | --- | --- |
| **Issue tracker** | Shows work history, blockers, status transitions | Done may be marked late/early; statuses may lag reality |
| **Git / CI / release logs** | Shows changes, integration, tests, deployments | One commit does not equal one PBI or user value |
| **Support / incident data** | Shows real bugs and friction | Many affected users do not report; one bug generates multiple tickets |
| **Product analytics** | Observes product usage behavior | May miss untracked users; must respect data privacy |
| **Interviews** | Explains mechanisms, dependencies, implicit agreements | Memory can be biased; requires cross-checking |
| **Flow visualization workshop** | Helps teams understand the same journey | High-ranking people may dominate discussion |
| **Surveys** | Signals collaboration and work experience | Small samples, response bias, and privacy risks |

### Avoid Cherry-Picking Data to Prove a Predetermined Conclusion

If leadership wants to prove the team needs Scrum, picking only stories that waited at Sprint start may miss that most delay sits in **release approvals**. Data should answer questions, **not legitimize a pre-selected solution**.

### State Clearly What Is Unknown

For example: “There are no reliable timestamps from when a user submits a request to when the PO accepts it”; do not report lead time to one decimal place. Add a measurement event to the flow and collect fresh data before claiming trends.

## 14. Diagnostic Interviews and Workshops Without Turning Them into Blame Sessions

A good workshop helps the group **build a shared map and surface differences in reality**. Facilitators must prevent senior titles from defining causes on behalf of the people doing the work.

### Sample Interview Questions by Role

| Role group | Useful open questions |
| --- | --- |
| **Learners / support** | When do users fail to reach their goal? When fixes are needed, how does feedback reach the development team? |
| **Product Owner** | What makes a PBI hard to prioritize or finalize? When do you learn a product hypothesis is wrong? |
| **Developers** | Which recent story was blocked longest? What can you decide on your own? How does test/CI feedback behave? |
| **Testers / QA** | At what stage are bugs usually found? Which scenarios are hardest to reproduce? |
| **Operations** | Which releases get delayed? When failures happen, how are they detected, mitigated, and recovered? |
| **Security / compliance** | Which constraints are mandatory? Can risk-based evaluation replace approving every variable rename? |
| **Leadership / stakeholders** | Which outcomes matter most? What are the budget, accountability, and authority boundaries? |

### Illustrative 60–90 Minute Workshop

1. **State goal and safety:** assess the system, not rank individuals.
2. **Pick one real PBI:** trace from request to availability.
3. **Map steps and loops:** include waiting for decisions, rework, testing, and release.
4. **Mark data and uncertainty:** what has timestamps versus what is still a hypothesis.
5. **Hear multiple roles:** business, Developers, testers, and operations all get a turn.
6. **Pick a few testable problems:** do not rush to vote on a “winning framework.”
7. **Assign owners for gathering further evidence** and a review date.

### A Workshop Should Not Pretend to Have All Answers

After the session, contradictions may remain: the PO says stories wait on APIs, while Developers say stories wait on business rules. Inspect **one or two real items** together and verify their history. Do not turn disagreements into judgments about others' ethics or attitudes.

## 15. Using 5 Whys, Cause-Effect Diagrams, and Falsifiable Hypotheses

Once you see where work slows down, ask **why** and whether the proposed cause has enough evidence.

### Example Question Chain on Review Waiting

1. Why did the story take long to reach Done? Because it waited nearly four days for PR review.
2. Why did the PR wait so long? The qualified reviewer was handling multiple PRs and incidents simultaneously.
3. Why were too many PRs waiting on one person? The team had not distributed knowledge in the learning-access module.
4. Why was knowledge concentrated? Past critical changes were usually owned by one person without pairing or documentation.
5. Why has this not improved? Delivery targets only count code-complete stories, ignoring **queues and end-to-end completion capability**.

This is an **illustrative causal chain to verify**. A real system may involve other factors: oversized PRs, flaky tests, missing tooling, security requirements, or unprioritized reviews. 5 Whys does not have to stop strictly at the fifth question, nor does it prove causality.

### Turning It into an Empirical Hypothesis

> “If we use pairing/knowledge sharing and prioritize reviewing small PRs for the learning-access module, review wait time for similar stories will decrease, **without increasing regression defects or violating DoD**.”

This hypothesis is **falsifiable**. If tried and the numbers do not drop, the team must adjust its investigation rather than claiming success simply because pairing took place.

### Multi-Group Cause Diagram

~~~mermaid
flowchart TD
    A["Symptom: long lead time and late defect detection"] --> B["Demand: unclear priority/AC"]
    A --> C["Flow: WIP, review and release queues"]
    A --> D["Technical: CI/testing/integration"]
    A --> E["Organizational: decision rights, dependencies"]
    A --> F["Data: legacy, cache, concurrency"]
    A --> G["Collaboration: late feedback, unsafe to report bugs"]
    B --> H["Select testable hypotheses"]
    C --> H
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I["Run bounded change with guardrails"]
~~~

### Distinguish Defect Cause from Late Detection Cause

A duplicate-enrollment defect may originate from **two concurrent requests** and a missing DB constraint. Its escape to production may happen because **unit tests only run sequentially** and integration tests are absent. Improvement must address **both the error-creating mechanism and the missing feedback layer**, not merely tell QA to “test more carefully.”

## 16. Assessing Change Readiness and Practical Constraints

A proposed intervention may be technically sound yet impossible to deploy immediately due to **authority, contracts, data, time, or organizational capacity**.

### Readiness Questions

| Area | What to ask | Example constraint |
| --- | --- | --- |
| **Sponsorship / direction** | Is someone accountable for outcomes and removing blockers outside team authority? | Nobody has authority to change cross-department approval processes |
| **Capacity** | Does the team have enough time for delivery, operations, and trying improvements? | Currently supporting cohort launch; hard to make major platform changes |
| **Architecture / infrastructure** | Can changes be integrated automatically and reliable test environments created? | Shared database without safe test fixtures |
| **Data** | Are there restrictions on accessing, processing, and using personal data? | Cannot copy production learner data to personal laptops |
| **Security / compliance** | Which constraints are mandatory, and who is authorized to change policies? | Permission checks must remain server-side |
| **Contracts / dependencies** | Which APIs do partners or current clients depend on? | Cannot remove old JSON fields immediately |
| **Skills and decision rights** | Does the team have the knowledge and authority to self-decide? | Every API change requires another team's confirmation |
| **Feedback culture** | Can people admit not knowing, raise defects, and propose fixes? | Individual KPIs currently incentivize hiding blockers |

### Do Not Use “Readiness” Assessments as an Excuse for Endless Delay

You do not need perfect conditions to test a small, safe, reversible improvement. Even without ideal CI, a team can **clarify acceptance criteria before coding** and log business wait time. What matters is **keeping experiment scope within guardrails**.

### Do Not Use a Single Aggregate Score to Hide Conflicts

If an organization scores “7/10 on Agile readiness” while **nobody owns data security**, the overall score cannot support release decisions. Non-tradeable risks must be surfaced separately to the appropriate authority.

## 17. Prioritizing Problems Before Choosing Solutions

After diagnosis, teams often have many findings. Prioritize based on **impact and potential to learn something useful**, not meeting visibility or the persuasiveness of powerful voices.

### Illustrative Priority Matrix

| Current-state issue | Impact | Evidence / uncertainty | Testability | Action direction |
| --- | --- | --- | --- | --- |
| **Bug granting access to PENDING** | Potentially severe, unacceptable | Confirm scope and mechanism immediately | API tests / incident process exist | **Respond immediately**, do not wait for transformation experiments |
| **Many stories waiting on business rules** | High lead time and rework | 8/14 stories had recorded blockers; exact cause unclear | Can pilot Three Amigos | Pick small experiment and measure |
| **PRs waiting long for review** | Delays Done and late integration | Timestamps exist but lack categorization | Can test WIP / smaller PRs | Form hypothesis and verify |
| **Replacing the entire work tracking tool** | Unclear benefit | Mostly one team's perception | High switching cost | Deprioritize until tool problem is proven |
| **Progress cache sync lacking tests** | Risk of corrupting learner data | Reproducible defect exists | Can add integration tests | Prioritize prevention |
| **Teams use different ceremonies** | No direct impact observed | Only formal differences | Easy to impose uniform rules | Do not treat as a problem if outcomes are good |

### A Reasonable Ordering Approach

1. **Mandatory / actively harmful risks** are addressed first via proper processes.
2. **High-impact end-to-end bottlenecks** are prioritized for investigation and reduction.
3. **Small-testable hypotheses** are selected for early learning instead of big-bang changes.
4. **Ideas lacking problem evidence** stay in a proposal pool rather than becoming committed work.

This is not a rigid scoring algorithm. Consider **authority scope, value, quality, and capacity** before deciding.

## 18. Choosing Scrum, Kanban, XP, or a Combination After Diagnosis

No single framework answers every organization's problems. Each approach targets a set of problems; the choice must tie to **the mechanism needing improvement**.

| Prominent current-state issue | Potentially useful practices | Why | What it does not solve by itself |
| --- | --- | --- | --- |
| **Complex product, shifting needs, hard to pre-specify value** | **Scrum** with purposeful Product Goal, Sprint Goal, Increment, Review, and Retrospective | Creates cadence for empiricism, transparency, and adaptation | Does not automatically provide CI, TDD, or organizational authority |
| **Continuous varied arrival, backlog pileup, unstable wait times** | **Kanban**: visualize flow, explicit policies, WIP, work item age, SLE | Surfaces and regulates queues via data | Does not resolve ambiguous product rules |
| **Regressions, hard-to-change code, late integration** | **XP**: TDD, CI, refactoring, pairing, simple design | Increases technical feedback and change safety | Does not replace product management or data policy |
| **Too much end-to-end waiting and handoffs** | **Lean / VSM**, value stream optimization, smaller batch sizes | Exposes local optimization and unnecessary wait | Does not supply team structure or automated tests |
| **Unclear requirements, frequent business rework** | **User stories, ATDD / Three Amigos, discovery–delivery** | Aligns on examples before coding | Does not eliminate external approvals or hard deadlines |
| **Complex legal / security constraints** | Risk-based governance, guardrails, contract tests, integration controls | Enables empowerment within safe boundaries | Cannot remove mandatory obligations by changing frameworks |
| **Distributed teams struggling to be heard** | Working Agreements, async RFCs, decision logs, facilitation | Expands participation and decision transparency | Does not fix harmful behavior or permission risks |

### Scrum and Kanban Are Not Mutually Exclusive

A Scrum Team can use **Kanban practices** to improve flow within a Sprint while applying **TDD/CI/refactoring from XP** to sustain quality. However, preserve Scrum's accountabilities, events, and commitments if the organization states it is using Scrum per the Scrum Guide.

### Do Not Apply XP as a Slogan Checklist

If there is no test environment or existing tests fail randomly, ordering “every team must do 100% TDD starting next week” creates pressure without improving feedback. Pilot it on **one module with clear risk/value**, invest in skills, and evaluate effectiveness.

### Do Not Force Every Team onto the Same Cadence

A product team needing to discover and deliver Increments per Sprint differs from an operations team handling continuous incidents. Organizational goals should center on **value flow and coordination**, not forcing every board to have the same columns and every meeting the same duration.

## 19. From Findings to Falsifiable Hypotheses and Small Experiments with Guardrails

Diagnosis only creates value when it leads to **verifiable changes in real work**.

### Improvement Experiment Template

~~~text
ID / problem:
Observation source and baseline:
Impact on users / flow / quality:
Mechanism hypothesis:
Change to try:
Scope / work type / cohort:
Tracking owner and collaborators:
Required authority / dependencies to settle:
Start and review dates:
Execution evidence:
Outcome / flow metric with clear boundaries:
Mandatory guardrails:
Criteria to keep, adjust, or stop:
Unknowns:
~~~

### Example: Reducing Late Business Rule Questions

**Observation:** among 14 recent stories, eight were blocked because enrollment status or learning access rules were unclear.

**Hypothesis:** if business representatives, a Developer, and a tester align on a few acceptance examples before starting high-risk stories, fewer stories will get blocked mid-work.

**Experiment:** run short Three Amigos sessions for **five high-risk user stories** over two weeks; do not require every technical task to go through a long ceremony.

**Execution evidence:** five stories have Gherkin/decision-table examples and confirmed rule owners.

**Expected outcome:** fewer stories blocked by missing rules and lower decision wait time; no fixed percentage reduction claimed upfront.

**Guardrails:** do not inflate preparation overhead excessively; do not create a false sense that a story is Ready when security risks remain; do not weaken DoD.

**Review milestone:** after enough stories move through the flow, compare data and decide to **keep, adjust, or stop**.

### Do Not Call “Held Five Sessions” a Success

That is only an **output**. If stories still stall in the same place or questions still recur, investigate other causes such as **lack of decision authority, cross-team dependencies, or missing test data**.

## 20. A Capability-Driven Change Roadmap Instead of “Big Bang”

Current-state assessment does not require a multi-year transformation plan. With proper scope, build a **short sequence of learning steps**, each generating information for the next decision.

### Three Illustrative Phases, Not a Rigid Formula

| Phase | Focus | Signals needed before scaling |
| --- | --- | --- |
| **Understand current state** | Pick value stream, data, interviews, flow map, issues/constraints | Several evidence-backed causes; unknowns explicitly listed |
| **Test scoped improvements** | Change WIP policy, add acceptance tests, fix CI or decision mechanisms | Clear owner, guardrails, baseline, and real feedback |
| **Adjust / scale** | Keep effective practices, train, update governance and cross-team interfaces | Benefits persist in new contexts; costs and risks are acceptable |

If a coordination schedule is needed, an organization may use **30–60–90 day** review checkpoints, but **never treat those durations as mandatory**. A security flaw needs immediate action; a cross-team structural change may require longer testing and compliance timelines.

### Does Change Management Need Its Own Product Backlog?

Teams can use a lightweight **Improvement Backlog** to make problems, experiments, owners, evidence, and decisions visible. There is no need to build a separate reporting bureaucracy if improvement items fit within daily work, Sprint Backlogs, or Kanban boards.

### Do Not Scale Simply Because One Pilot Has Nice Numbers

An experiment on a small team with clean data and full decision authority may behave differently in a team constrained by external vendors. Before scaling, check **whether the conditions enabling success exist in the new place**, whether guardrails fit, and what must be adapted.

## 21. Case Study: A Learning Platform Wants a “Company-Wide Agile Transformation”

### 21.1. Context

A company develops a course management platform. The team includes a Product Owner, Developers, testers, operations, and learner support; certain data decisions involve information security and budget owners.

Initially, leadership wants:

- All teams using two-week Sprints.
- Everyone reporting story points daily.
- QA sign-off at the end of every Sprint.
- Every product change approved by one final manager.

The assessment lead proposes **not choosing an implementation method yet**, starting instead with three user stories that went through multiple steps and several recent incidents.

### 21.2. Illustrative Current-State Evidence

These are **illustrative data**, not an industry benchmark:

| Signal | Current-state observation | What remains inconclusive |
| --- | --- | --- |
| **15 standard stories over six weeks** | Median request-accepted → availability is 21 calendar days; team tool reports P85 as 38 days | Unclear whether distribution is stable |
| **Waiting patterns** | Many stories wait on business decisions and cross-team testing | Unknown share of each cause across the whole product |
| **Rework** | 7/15 stories recorded clarification/rule-fix requests after work started | Not yet classified between valuable learning vs misunderstanding |
| **CI** | Multi-session integration tests run manually close to release | Automation cost and stability not yet determined |
| **Release** | Some Increments meet DoD but wait for feature-flag enablement schedules | Need to separate DoD from availability |
| **Escaped defects** | 3 defects confirmed within the chosen measurement window | Insufficient basis to conclude trends or compare teams |
| **Decision rights** | Access rules and release schedules decided across multiple channels | No single reliable decision log |

**Do not treat the table's median/P85 as a commitment for upcoming PBIs.** They provide only initial investigative direction; metrics, percentile calculation, and work types still require confirmation.

### 21.3. Tracing a Real Story

The story “Continue learning for linear courses” followed this sequence:

~~~mermaid
flowchart TD
    A["Product Owner intakes need"] --> B["Story waits for clear access rules"]
    B --> C["Developers build UI and API"]
    C --> D["Wait for Identity team to confirm contract"]
    D --> E["Integration testing finds PENDING case"]
    E --> F["Fix access logic + add tests"]
    F --> G["Increment meets DoD"]
    G --> H["Wait for release schedule and flag enablement"]
    H --> I["Available to learners"]
~~~

Tracing the story reveals that coding **is not the bulk of the wait time**. Some delays stem from finalizing business logic and coordinating learning permissions, some from testing, and some from release policies.

### 21.4. Three Hypotheses Instead of a Framework Package

| Hypothesis | Small experiment | What to observe |
| --- | --- | --- |
| **Clarifying rules upfront reduces rework** | Three Amigos for permission/status stories | Business blockers, fix loops, prep time |
| **Early contract/security tests reduce late defects** | CI runs API contract and PENDING-denial tests | Mismatches caught, CI stability, escaped defects |
| **Reducing WIP/review queues lowers cycle time** | Finish-before-starting policy, review queue limit | Work item age, distribution, quality guardrails |

Do not automatically install a velocity-tracking system if the actual bottlenecks are **decision rights and integration**.

### 21.5. Pilot Decision

The group selects a clearly bounded stream: **standard user stories for enrollment and continuing learning**. The Product Owner confirms goals and business rules; Developers choose technical approaches; security authority is consulted on permission-impacting changes; operations defines rollout and recovery.

The **experiment goal** is not “become a textbook Agile team,” but:

> “Detect business and integration mismatches early, helping learners receive safer value slices with less wait time.”

### 21.6. Illustrative Post-Pilot Results Table

Suppose after a trial period, the team delivers **12 stories of the same type**, with median lead time at 17 calendar days and P85 at 28 days under the same tooling and conventions; only 1 defect is confirmed in the corresponding window.

| Signal | Before trial | After trial | Proper reading |
| --- | ---: | ---: | --- |
| Median lead time | 21 days | 17 days | 4-day reduction (~19% relative) in observed sample |
| P85 lead time | 38 days | 28 days | Slow tail appears shorter; sample still small |
| Defects found post-release | 3 | 1 | Insufficient to conclude a long-term trend |
| Observed stories | 15 | 12 | Two sets may differ in difficulty, demand, and volume |

**You cannot infer** the trial changes were the sole cause. Check consistency of definitions, story similarity, unfinished items, cohort launch timing, staffing changes, and defect detection levels.

### 21.7. Responsible Conclusion

The team sees positive signals to **continue or conditionally expand** certain practices. If severe permission bugs remain, preserving safety guardrails outweighs saving a few days of lead time. The organization can decide **not to impose identical ceremonies on every team**, letting each value stream choose operating practices within shared governance boundaries.

## 22. Measuring Transformation Success Without Playing “Hit the KPI”

A change program can make dashboards look green without improving value. Therefore, use a **balanced set of measures** and responsible data interpretation.

| Perspective | Example indicator | Pitfall to avoid |
| --- | --- | --- |
| **User value** | Share of eligible learners opening the right lesson, verified experience | Counting only shipped features |
| **Flow** | Lead/cycle time, WIP, throughput, work item age | Shifting start points or excluding unfinished tasks |
| **Quality** | Escaped defects by severity, contract failures, recoverability | Counting raw bugs, incentivizing underreporting |
| **Learning capability** | Time from hypothesis to feedback, backlog decisions changed by evidence | Counting experiments without reviewing lessons |
| **Collaboration** | Decision wait time, cross-team blockers, voluntary psychological safety feedback | Ranking individuals by message count or speaking frequency |
| **Sustainability** | On-call load, overtime, team stability | Gaining speed through burnout |
| **Governance and risk** | Guardrails, clear decision rights, data incidents | Treating every removed approval as success |

### Output vs. Outcome Indicators

~~~text
Change outputs:
  - Created board with WIP limits
  - Ran 5 Three Amigos sessions
  - Added contract tests

Outcomes to observe:
  - Fewer stories blocked for missing rules
  - Fewer API contract breaks during related changes
  - More reliable lead time from need to availability

Guardrails:
  - No increase in permission/data-loss defects
  - No skipping DoD or mandatory testing
  - No unsustainable meeting or on-call burden
~~~

### Avoid Metrics That Incentivize Dysfunctional Behavior

If rewarded for **high velocity**, teams may inflate story points. If rewarded for **“zero defects,”** teams may stop logging bugs. If KPIs mandate every team achieve the same **Scrum maturity score**, people will paint checklists green while bottlenecks remain intact.

It is better to ask: **“What did we learn, which changes have evidence of improvement, and what risks remain?”**

## 23. Anti-Patterns to Avoid When Assessing and Choosing Changes

| Anti-pattern | Consequence | Correction |
| --- | --- | --- |
| **Picking Scrum before understanding the problem** | Changes meeting schedules without reducing queues or rework | Assess value stream, risks, and needs first |
| **Evaluating via ceremony checklists** | Labels teams not following the mold as “less Agile” | Tie assessment to value, flow, quality, and learning |
| **Interviewing only leadership** | Misses dependencies and actual daily work | Interview practitioners, support, and users |
| **Interviewing only Developers** | Misses product decisions, operations, and obligations | Take an end-to-end perspective |
| **Using only dashboards** | Hides implicit policies and reasons for waiting | Inspect real work items and triangulate |
| **Trusting only interviews** | Memory and perception can be biased | Cross-check timestamps and real cases |
| **Calling all wait time waste** | Risk of removing valuable safety controls | Separate necessary waits from improvable delays |
| **Mixing lead time and cycle time** | Wrong comparisons and forecasts | Define start/end, item type, and time units |
| **Counting only Done items** | Ignores aging stalled work | Track Work Item Age and intake age |
| **Equating test coverage with total quality** | Misses API, data, security, and concurrency | Test across layers based on risk |
| **Blaming QA when defects escape** | Hides problems instead of fixing systemic causes | Evidence-based postmortems and defense layers |
| **Using maturity scores to rank teams** | Encourages cosmetic reporting | Use internal improvement data with context |
| **Forcing identical ceremonies on all teams** | Mismatches product, ops, and support flows | Pick practices by problem while keeping shared goals |
| **Starting too many experiments at once** | High WIP makes it hard to tell what worked | Pick few, assign owners, guardrails, and review points |
| **Lacking decision authority** | Experiments stall and teams lose autonomy | Clarify authority and escalation |
| **Skipping compliance to cut lead time** | Raises data and contractual risks | Risk-based governance and appropriate checks |
| **Creating actions without checking impact** | Completes tasks without proving improvement | Track output, outcome, and guardrails |
| **Declaring success from tiny samples** | Confuses correlation with causation | Note uncertainty, check context, keep monitoring |
| **Ignoring users after rollout** | Delivers useless features faster | Combine analytics, feedback, and Product Goal |
| **Driving change via mandates and punishment** | Erodes psychological safety; risks get hidden | Clarify goals, invite feedback, support change |
| **Swapping tools instead of policies** | Same waiting process inside new software | Identify specific bottlenecks; test policy changes first |

### Signals to Pause and Revisit the Change Program

If quality drops, security incidents appear, teams repeatedly work overtime, or users stop receiving value, revisit **the change hypotheses and safety boundaries** rather than pushing forward solely because a transformation roadmap was announced.

## 24. Minimal Current-State Assessment Document Template

A useful assessment output should be concise enough for decision makers to **read, verify evidence, and select experiments**.

~~~text
VALUE STREAM NAME:
Users / need / context:
Assessment goal and decision to support:
In-scope / out-of-scope boundaries:

1. CONFIRMED CURRENT STATE
   - Actual end-to-end step diagram:
   - Start/end boundaries and item types:
   - Observation count, period, data sources:
   - Lead/cycle time, WIP, throughput, aging, blocked time:
   - Defects/quality, user feedback:
   - Mandatory constraints:

2. UNKNOWNS
   - Missing data:
   - Divergent perceptions across roles:
   - Interpretation risks:

3. PRIORITY PROBLEMS
   - Symptoms and impact:
   - Mechanism hypotheses / supporting evidence:
   - What could falsify each hypothesis:

4. IMPROVEMENT OPTIONS
   - Small experiment:
   - Tracking owner and decision authority:
   - Trial window and review milestone:
   - Outcome/flow metrics and guardrails:
   - Dependencies / prerequisites:

5. POST-TRIAL DECISION
   - Execution evidence and results:
   - Uncertainties / side effects:
   - Keep / Adjust / Stop / Gather more evidence:
   - Owner of next step:
~~~

### Do Not Write “Root Cause” Before Verification

In the problem section, use labels such as **“mechanism hypothesis,”** **“supporting evidence,”** and **“unknowns”** where appropriate. A report with clear limitations supports better decisions than one making confident claims on thin data.

### No New Software Needed to Produce This Document

An existing work board, shared document, and CI/release history are enough for the initial stage. New tools should solve **a proven problem**, not act as a prerequisite to start learning.

## 25. Practice Exercise: Diagnosing Before Deciding to “Move to Scrum”

### 25.1. Context

A ten-person team develops a learning platform. Leadership mandates adopting Scrum next Sprint because “features ship slowly and QA often finds bugs right before release.”

The team gathers the following facts:

1. Out of **14 recent standard user stories**, **8 stories were blocked** after starting because business rules were not yet confirmed.
2. Median **work-start → DoD** is **12 calendar days** per the team's definition; reliable data for request → availability is lacking.
3. Much time is spent in the Review/Test queue; detailed timestamps do not yet separate code review waiting from environment waiting.
4. Most code is merged near the end of the cycle, and integration tests are usually run manually.
5. **Two authorization bugs** were discovered post-release; one involved the PENDING status.
6. The Product Owner receives requests directly from multiple stakeholders, and backlog order changes without recorded decisions.
7. Operations must satisfy data-verification obligations before expanding rollouts.
8. Some Developers suggest Kanban with WIP limits; others want to start TDD.
9. A stakeholder wants every PR signed off by a manager to “ensure accountability.”
10. Several members in another time zone hesitate to speak in meetings but write very clear technical comments in issues.

### 25.2. Tasks

1. Write the **assessment purpose** as a decision question rather than a framework name.
2. List **five evidence-backed symptoms** and **three unknowns** needing further measurement.
3. Choose **start/end points** for two metrics: user lead time and execution cycle time.
4. Calculate the percentage of stories in the sample blocked by business rules; explain the sample's limitations.
5. Sketch or describe the value stream from request to learner usability.
6. Formulate **three causal hypotheses** testable with evidence.
7. Choose **no more than two initial experiments**, specifying scope, owner, and review milestone.
8. Propose one **outcome metric**, two **flow/quality metrics**, and at least two **guardrails**.
9. Distinguish which issue requires **immediate response** versus which can be tested as an improvement.
10. Explain why simply imposing two-week Sprints **may not** resolve the problems.
11. Show how Scrum, Kanban, or XP can be used **by problem** rather than by trend.
12. Describe how to handle the demand “every PR must have manager sign-off” within proper governance.

### 25.3. Reference Solution – Questions and Boundaries

**Assessment purpose:** “Why do user stories take so long from service acceptance to learner usability, and why are authorization defects found late? What small changes reduce waiting, align requirements, and protect DoD?”

**Proposed boundaries:**

- **Customer / request lead time:** valid request received (or accepted for service per clear policy) → actual availability for the target learner cohort, in calendar days.
- **Execution cycle time:** work started per team policy → Increment meets Definition of Done.
- **Release waiting time:** DoD → availability, measured separately if release queuing needs visibility.

Do not take the 12-day median cycle time and claim “users only wait 12 days,” since steps exist before Work Started and after DoD.

**Share with business blockers in the sample:**

~~~text
8 / 14 × 100% ≈ 57.1%
~~~

This is the **proportion among 14 observed stories**, not an exact probability for all future stories. Clarify when “blocked” is recorded, severity, story types, and data source.

### 25.4. Reference Solution – Hypotheses

**Hypothesis A:** unaligned acceptance criteria before Work Started cause many stories to wait. Verify by inspecting sample stories, when questions are raised, who decides, and wait times.

**Hypothesis B:** high WIP combined with large PRs turns Review/Test into a bottleneck. Verify WIP, item age, Ready for Review timestamps, first feedback latency, and integration-environment time.

**Hypothesis C:** missing early API/security and integration tests push authorization bugs close to release. Check DoD, test suites, merge timing, and escaped defect history.

These are **three distinct hypotheses that may all be true simultaneously**, not a contest for a single cause. Backlog churn and ambiguous decision rights can also be an additional evidence-backed hypothesis.

### 25.5. Two Feasible First Experiments

| Element | Experiment A: clarify business rules upfront | Experiment B: early integration / testing |
| --- | --- | --- |
| **Problem** | Many stories blocked due to missing rules | Authorization defects appear near release |
| **Action** | 20-minute Three Amigos on 5 high-business-risk stories | Add API tests for PENDING/ACTIVE and run in CI for the relevant module |
| **Owner** | PO / lead Developer, tester collaborating | Lead Developer, tester/CI collaborating |
| **Scope** | Upcoming learning-access / enrollment stories | One learning-access API contract with identified risk |
| **Execution evidence** | Acceptance examples, open questions, and authorized decision maker | Tests catch wrong permissions when reproduced; pipeline runs reliably |
| **Expected outcome** | Fewer late business blockers | Catch permission risks before release |
| **Guardrail** | No excessive ceremony overhead; no skipping mandatory checks | Do not weaken DoD; do not ship invalid permissions |
| **Review milestone** | After trial stories pass through the flow with data | Once tests run steadily and related changes are observed |

The team may choose a Kanban WIP/review experiment instead of one of the above if evidence shows **queues are the primary bottleneck**. There is no mandatory single framework answer.

### 25.6. Addressing Tough Decisions

**Two authorization bugs:** first verify and mitigate impact per security/incident policy, add reproduction tests, and inspect affected data. Do not wait for a transformation program to fix active defects.

**Demanding manager sign-off on every PR:** ask what went undetected in past incidents; classify changes by risk. Use **peer code review by expertise, mandatory API/security tests, contract tests, and escalation when crossing authority** instead of turning one manager into a queue for every PR. If organizational policy mandates it, comply while proposing risk-based adjustments to the proper authority.

**Distributed team:** provide documentation and feedback channels ahead of decisions, record decision owners, and never treat after-hours silence as consent. Input channels must allow information to influence real decisions.

**Scrum / Kanban / XP:** Scrum helps when the team needs a Product Goal, Sprint Goal, and product feedback cadence; Kanban helps visualize WIP/aging and cut waiting; XP provides TDD, CI, and refactoring to reduce regressions. Practices can **complement one another**, provided they are applied according to actual goals and capacity.

### 25.7. Sample Recommendation Summary

> **Findings:** system slowness appears linked to unclear requirements, late integration, and Review/Test queues; customer lead-time data is missing. **Priorities:** protect learning access immediately; pilot early acceptance-criteria clarification and API testing; log timestamps to verify where waiting occurs. **Undecided:** whether to change frameworks company-wide or swap tools. **Verification:** after a comparable batch of stories, compare blockers, work item age, lead/cycle time, quality, and user feedback. **Guardrails:** DoD, permissions, data integrity, and sustainable pace must not be traded off.

This assessment result is **far more useful** than concluding “the team is at maturity 2/5 and must adopt Scrum.”

## 26. Checklist Before Choosing How to Change

- [ ] Clearly stated the **user problem or value stream** to improve instead of setting a goal to “become Agile”?
- [ ] Distinguished **Agile ceremonies, structural changes, and actual outcomes**?
- [ ] Explicitly defined the assessment scope and **decisions to support**?
- [ ] Defined the **unit of work, start/end points, work types, and cohort**?
- [ ] Mapped the **actual value stream**, including waits, rework, integration, and release?
- [ ] Triangulated **work data, practitioners, and real cases**?
- [ ] Defined lead/cycle time, WIP, throughput, and aging **consistently**?
- [ ] Examined **unfinished items and aging queues**, not only delivered stories?
- [ ] Distinguished **symptoms, mechanisms, hypothesized causes, and evidence**?
- [ ] Transparently documented unknowns and data limitations?
- [ ] Assessed **user feedback, Product Goal, backlog, and acceptance criteria**?
- [ ] Assessed **DoD, CI, multi-layer testing, quality, post-release defects, and recoverability**?
- [ ] Examined **decision rights, cross-team dependencies, governance, and mandatory constraints**?
- [ ] Protected **psychological safety and privacy** in interviews and surveys?
- [ ] Handled active data/security risks **immediately** without waiting for an Agile roadmap?
- [ ] Formulated **falsifiable hypotheses and verification methods** before picking solutions?
- [ ] Prioritized by **impact, risk, uncertainty, and testability**, not personal preference?
- [ ] Treated Scrum, Kanban, XP, Lean, and ATDD as **means for specific problem types**?
- [ ] Avoided imposing **identical frameworks, Sprint lengths, or tools** on every team without context?
- [ ] Scoped initial experiments with **small boundaries, owners, decision rights, and review dates**?
- [ ] Established appropriate **baselines, output/outcome signals, and guardrails**?
- [ ] Avoided using velocity, story points, meeting counts, or maturity scores as sole proof of success?
- [ ] Documented **sample sizes, definitions, and confounding factors** in before/after conclusions?
- [ ] Created mechanisms to **adjust or stop** ineffective experiments while still learning?
- [ ] Checked **scaling prerequisites** and side effects on other teams if a pilot succeeds?
- [ ] Kept users, quality, and sustainable pace as criteria after changes?

**Takeaway:** **Agile transformation starts by understanding the current system, not by picking a framework or renaming meetings.** Trace a real value stream, define measurement boundaries, examine wait times, quality, decision rights, user needs, and unknowns. From there, select **a few verifiable change hypotheses**, test within a safe scope, measure flow–outcome–quality together, and adapt based on feedback. This keeps Scrum, Kanban, XP, and Lean as **tools for iterative delivery, early learning, and continuous improvement**, rather than ends in themselves.
