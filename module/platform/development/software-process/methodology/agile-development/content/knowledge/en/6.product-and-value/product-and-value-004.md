# Combining Needs Discovery with Solution Delivery

## 1. The Problem: Building the Solution Right Can Still Miss the Right Need

A software development team can write clean code, deploy consistently, keep defects low, and finish every user story on time while still producing little meaningful result for users. The reason can be simple: the team built a solid solution for a **problem users do not actually face**, or solved only a minor part of the need.

For example, an online learning platform notices many learners drop out mid-course. A quick proposal is to build badges, reward points, and leaderboards. Yet the team does not yet know why learners leave: are they busy, are lessons too long, is the content too hard, do they feel no sense of progress, or can they not find the next section? Building the entire rewards system right away bets substantial engineering time on an **untested assumption**.

In Agile, **incremental product delivery** checks whether software works and creates value; **early feedback** helps the team see what needs to be done differently; **continuous improvement** refines how discovery, building, and collaboration work. To turn those three elements into a learning loop, combine:

- **Product discovery:** understanding users, problems, opportunities, and options; reducing uncertainty before committing large investments.
- **Product delivery:** building, testing, integrating, releasing, and operating product capabilities that meet quality standards.
- **Post-delivery value evaluation:** observing whether changes improve real-world outcomes, then continuing discovery or adapting the backlog.

These two activities **are tightly linked and can run in parallel**. Discovery is not an elongated phase to "lock down all requirements" before coding; delivery is not merely executing an immutable specification.

> Central question: **Are we solving the right problem with a solution that can be used, operated, and shown to create measurable impact?**

## 2. Distinguishing Discovery, Delivery, and Value Validation

| Dimension | Needs & solution discovery | Development & delivery | Bridge between the two |
| --- | --- | --- | --- |
| **Core question** | Who has the problem? Why? Which options are worth trying? | How do we make that capability run accurately, safely, and reliably? | Did what we deliver solve the right problem? |
| **Evidence** | Interviews, observation, behavioral data, concept tests, assumption checks | Tests, integrated source code, performance, security, operational feedback | Real usage data, business results, qualitative feedback |
| **Typical outputs** | New insights, hypotheses, prioritized options, clarified risks | Increment meeting Definition of Done, releasable build, operable system | Decisions to continue, adjust, expand, or stop |
| **Primary risk** | Building products users do not need or cannot use | Buggy, hard-to-maintain, unsafe, or undeployable solutions | Equating feature count with value |
| **Unit of work** | Questions, opportunities, hypotheses, experiments | User stories, tasks, increments, releases | User outcomes and learnings used to order the backlog |

**Discovery is not just UX research.** It also requires understanding technical feasibility, operations, business model, data, legal constraints, and risk exposure. **Delivery is not just coding.** It includes detailed design, testing, data protection, deployment, system observability, user guidance, and operational support.

A prototype helps assess whether users understand an interaction flow; it does not prove the system handles real transactions. An increment running in production proves delivery capability; it does not automatically prove the feature increases value. Each kind of evidence must be interpreted strictly for the question it can answer.

### Separating Outputs from Outcomes

- **Output:** number of screens, endpoints, completed stories, release versions, or available features.
- **Outcome (for users):** learners find suitable courses faster, enroll successfully, complete lessons, wait less for support.
- **Impact (longer-term):** stronger learner retention, lower support costs, improved business performance, or better learning outcomes.

An output may be a necessary condition for an outcome, yet user behavior and external factors sit in between. Teams should track both delivery quality and usage outcomes, avoiding the conclusion that "finishing the feature" equals "meeting the need."

## 3. Four Types of Risk to Examine When Choosing a Solution

Before committing heavily to building a large solution, a team should examine at least four questions:

1. **Value / desirability risk:** Is the user need important enough, and will users choose to use the solution?
2. **Usability risk:** Can users understand and perform the intended behavior in a real context?
3. **Feasibility risk:** Can the team build, integrate, and operate the solution within current constraints?
4. **Business / organizational viability risk:** Does the solution fit organizational goals, costs, legal rules, policies, and operations?

| Example option for learning platform | Uncertainties | Initial checks |
| --- | --- | --- |
| Send nightly study reminders | Do learners want reminders, or find them annoying? | Interviews and small opt-in trial |
| Let learners pick a short track | Will learners understand the track and get started? | Interactive prototype and task observation |
| Auto-grade submissions with AI | Are results reliable, data-safe, and within cost limits? | Technical spike, quality evaluation on suitable dataset, constraint check |
| New payment integration | Does it handle reconciliation, refunds, and organizational obligations? | Consult finance/operations and run controlled integration test |

Being able to build fast is not sufficient reason to pick a feature. Conversely, a clear user need does not erase security or feasibility risks. All four lenses must be evaluated **before and during** development; when new evidence emerges, priorities may shift.

## 4. Two Linked Loops Within One Product

The **dual-track Agile** model often describes continuous discovery and delivery. "Two tracks" does not mean splitting into isolated analysis and engineering teams, nor one-way spec handoffs. People covering product, design, engineering, testing, and operations need shared context and joint accountability for outcomes.

~~~mermaid
flowchart LR
    O["Product goals & opportunities"] --> H["Discovery: observe & form hypotheses"]
    H --> E["Test ideas / risky assumptions"]
    E --> P["Prioritize evidenced options"]
    P --> D["Delivery: build value slices, test, integrate"]
    D --> R["Release appropriately & observe"]
    R --> L["Measure outcomes, gather feedback & learn"]
    L --> O
    L -. "New problem discovered" .-> H
    D -. "New technical constraint" .-> E
~~~

The discovery loop produces **decisions on what to build and why**. The delivery loop produces **working software and evidence from real usage**. Solving technical issues during delivery can also spark new discovery questions—for instance, a good idea whose data synchronization cost is prohibitive leads the team to revisit options instead of pushing blindly to completion.

### What Does Continuous Discovery Mean?

Continuous discovery does not mean running interviews or A/B tests every single day. It means keeping the ability to **question, observe, and revise assumptions** at a cadence suited to product risk and rate of change. Some weeks require deep problem research; others focus on observing a release or resolving technical questions.

A small team may rely on brief user chats, regular metric reviews, and backlog refinement. Larger teams may add recruiting workflows and structured research. Forms vary, yet every product needs a reliable feedback channel.

## 5. A Seven-Step Workflow Combining Discovery and Delivery

### Step 1 – Align on Product Goal and Beneficiaries

Start with **problems and outcomes**, avoiding feature lists.

**Solution-led request:** "Add a leaderboard so learners study harder."

**Outcome-led goal:** "Help new learners return and finish a second lesson within seven days of their first lesson without creating anxiety or gaming behavior."

Goals can be quantitative if baseline data exists; otherwise, state the desired direction of change and define how to measure it. Distinguish those requesting a feature from end users, operators, and indirectly affected groups.

### Step 2 – Map Problems and Opportunities

Gather existing data, conduct interviews, or observe behavior to locate friction points. For example, along a learning journey:

~~~text
Discover course → View details → Enroll → Start lesson → Return → Complete
                     ↑                       ↑             ↑
               Benefit unclear       First lesson hard   Unsure where to resume
~~~

Each friction point is an **opportunity to investigate**, not a pre-decided solution. A team can use an opportunity solution tree: start from the desired outcome, branch into observed opportunities/needs, then list candidate solutions and experiments to test them.

Simple example:

~~~mermaid
flowchart TD
    A["Outcome: Increase rate of learners returning to lesson 2"] --> B["Opportunity: Unsure of next step"]
    A --> C["Opportunity: Hard to schedule study time"]
    B --> D["Idea: Clearer Continue Learning button"]
    B --> E["Idea: Personalized roadmap page"]
    C --> F["Idea: Opt-in study reminders"]
    D --> G["Check: observe task + test small slice"]
    F --> H["Check: demand survey + limited opt-in"]
~~~

Visualizing options preserves multiple candidates for one problem. Do not choose a solution merely because a library or mockup already exists.

### Step 3 – State Falsifiable Hypotheses and Prioritize Uncertainties

A useful hypothesis specifies **who**, **what changes**, **expected outcome**, and **what evidence would change the team's mind**.

> "For learners who finished lesson one but have not opened lesson two, if the course page prominently shows a 'Continue to next lesson' button, the rate of opening lesson two within seven days may increase because search time drops."

This hypothesis can be wrong. Learners might see the button yet lack time, find content too hard, or see no reason to continue. Therefore, list supporting assumptions and test the **most consequential, least evidenced** assumption first.

A lightweight assumption table:

| Assumption | Impact if wrong | Current certainty | Check step |
| --- | --- | --- | --- |
| Learners want to continue but cannot find the next lesson | High | Low | Observe a few study sessions, interview drop-off segment |
| System saves progress accurately enough | High | Medium | Verify real data and multi-device login scenarios |
| Showing the new button can be implemented quickly | Medium | Fairly clear | Short spike if integration uncertainty remains |
| UI change does not expose study data improperly | High | Needs confirmation | Check access controls and data protection |

No need to score down to decimals. The goal is helping everyone understand **why this check comes first**.

### Step 4 – Pick Cheap, Sufficiently Reliable Ways to Learn

Select validation methods based on the question, risk, and available evidence:

| Want to know | Appropriate check | What results still do not prove |
| --- | --- | --- |
| Do users really have this problem? | Interviews about past experiences, behavior observation, support tickets | Does not prove every user experiences it |
| Do users understand the proposed fix? | Interactive prototype with concrete tasks, observing actions | Does not prove full operational engineering readiness |
| Can an option be built on current platform? | Timeboxed technical spike, integration test | Does not prove users want it |
| Does a small change shift behavior? | Limited release, before/after tracking; A/B test if randomization & sample fit | Simple before/after does not prove causality |
| Does the effect last? | Observe across multiple cycles and user cohorts | Does not guarantee effectiveness in all future contexts |

**Set appropriate learning timeframes.** If an experiment takes nearly as long and costs nearly as much as building the full product, ask whether a smaller check can test the risky assumption. However, decisions involving personal data, money, safety, or legal obligations require commensurate diligence; "testing fast" never waives mandatory controls.

### Step 5 – Turn Findings into User Stories and Backlog Items

Once signals support a direction, the Product Owner or product lead places the chosen option into the ordered Product Backlog. A user story should clearly express need and value:

> As a learner who finished the first lesson, I want to open the next lesson directly from the course page so that I can keep studying without hunting for where I left off.

Stories need discussion across business, design, engineering, and testing; a short description does not replace acceptance criteria. Illustrative criteria:

~~~gherkin
Feature: Continue learning from current position

  Scenario: Learner has a next lesson
    Given the learner is logged in and entitled to this course
    And the first lesson is recorded as completed
    When the learner opens the course page
    Then the system displays the "Continue learning" action
    And selecting it opens the exact next lesson

  Scenario: Learner lacks access rights
    Given the user is not entitled to this course
    When the user tries to open a direct link to the lesson
    Then the system denies access to restricted content
~~~

This story is a **vertical slice** if it completes a real journey from display, progress lookup, authorization check, and navigation. Tasks like "design button," "build progress API," or "add database column" may live inside the story; individually, none proves value.

The backlog should be a **living list of options updated as we learn**, not a contract to build every early idea. Disproved hypotheses can be dropped or logged in a learning record so they do not resurface as validated needs.

### Step 6 – Build, Test, and Deliver the Increment

Discovery lowers the risk of choosing the wrong solution; delivery addresses the risk of building wrongly or operating unsafely. The team needs an appropriate **Definition of Done**: code reviewed, behavior and edge cases tested, integrated, compliant with relevant security/accessibility/performance standards, deployable, and observable for errors.

XP practices such as automated testing, continuous integration, pair programming when helpful, and refactoring support shipping small changes while preserving quality. A Scrum team delivers Increments across Sprints; a Kanban team completes and releases continuously along the flow. Neither framework requires waiting until all discovery ideas become complete documents.

**Completing an increment**, **deploying**, and **turning on for users** are three related yet distinct decisions. Teams can integrate code often, release under feature flags, and roll out gradually to observe. Account for rollbacks, data migrations, compatibility, and access permissions; toggling off a flag does not automatically undo already written data or sent notifications.

### Step 7 – Validate Value and Decide Next Steps

Once real users experience the change, check:

1. Are users **actually using** the new capability?
2. Are they **achieving the necessary outcome**?
3. Are there unintended effects on bugs, speed, accessibility, security, or other user groups?
4. Is evidence strong enough to expand, adjust, investigate further, or stop?

Decisions must feed back into the backlog and execution. If "Continue learning" gets many clicks yet lesson-two completion fails to rise, the issue may lie in lesson content or length—prompting deeper discovery rather than tweaking button colors.

## 6. End-to-End Example: From "Add Badges" to "Helping Learners Continue"

### 6.1. Initial Situation

Suppose an online learning product has **1,000 new learners completing lesson one** in a week, yet only **320 open lesson two within seven days**. The return rate by this definition is 32%. These are **hypothetical illustrative numbers**, not real survey data.

A stakeholder proposes building a badge system, assuming learners lack motivation. The Product Owner reframes: "Why do learners stop, and what outcome matters to them?" The team reviews data, interviews learners who did and did not return, and observes interactions on the course page.

### 6.2. Findings and Limitations

The team notes three initial signals:

- Some learners miss the link to the next lesson because it sits below a long resource list.
- Some understand navigation yet find lesson two too long to start.
- Others do not return because they are busy, even with no UI issue.

These are **observation-derived hypotheses**, insufficient to claim which cause dominates across all users. The team must check whether the research sample represents mobile learners, newcomers, different pacing needs, and churned users.

### 6.3. Alternative Options

| Option | Expected problem addressed | Validation before heavy investment |
| --- | --- | --- |
| Move "Continue learning" button to a prominent spot | Hard to find next lesson | Observe task completion; test a small slice |
| Split long lessons into shorter segments | Hard to start with limited time | Interviews, pilot one split lesson and inspect continuation rate |
| Opt-in study reminders | Learners intend to return but forget | Check reminder interest and test limited opt-in |
| Badges and reward points | Learners need extrinsic motivation | Validate motivation hypothesis and gaming risks before large build |

The team chooses to test **next-lesson discoverability** first because initial observations highlight a concrete bottleneck testable via a small step. This does not mean other options are worthless; they remain candidates when new evidence arrives.

### 6.4. From Concept Check to Usable Increment

**Discovery:** The team tests a prototype of the new button placement with a task: "Open the next lesson right after finishing lesson one." They watch whether users locate the action and understand the label. A successful prototype only signals usability.

**Delivery:** The team writes stories to build the real button, fetch progress and permissions from backend systems, route accurately, handle end-of-course states, test, and monitor errors. The first slice omits badges or multi-channel reminders.

**Post-release validation:** Where proper randomization is feasible, the team runs a controlled experiment. Counting by **unique learners**, observation window after lesson one, eligible group, and guardrails are defined before inspecting results.

Illustrative figures:

| Test group | Eligible learners | Opened lesson 2 in 7 days | Rate |
| --- | ---: | ---: | ---: |
| A – current UI | 250 | 80 | 32% |
| B – new button | 250 | 98 | 39.2% |

The observed difference is **7.2 percentage points**, or roughly a **22.5% relative increase** over group A. Still, **500 people in an example do not automatically guarantee statistical significance**. Inspect randomization balance, missing data, uncertainty bounds, test duration, variation across course types, and pre-agreed stopping rules. Avoid firmly claiming "the new button caused the lift" solely from an illustrative table.

### 6.5. Which Outcome Leads to Which Decision?

- If users find the button more easily and real usage evidence shows reliable improvement, expand gradually.
- If finding the button is easy yet learners still do not open the lesson, revisit assumptions; continue exploring time, difficulty, or motivation barriers.
- If the feature introduces access bugs, increases confusion, or causes data incidents, resolve risks before expanding.
- If the biggest barrier proves to be lesson length, the Product Backlog should prioritize content experiments over more UI polish.

Thus, a **delivery slice** does more than ship functionality; it generates fresh evidence for **follow-on discovery**.

## 7. Measuring Properly to Avoid Optimizing the Wrong Thing

Define **one primary outcome**, paired with leading indicators and guardrails upfront:

| Metric type | Example | Role |
| --- | --- | --- |
| **Primary outcome** | Share of learners opening lesson 2 within 7 days of finishing lesson 1 | Answers whether the targeted user problem improved |
| **Leading indicator** | Share seeing/clicking "Continue learning," task search success in tests | Helps explain mechanism of change |
| **Guardrail** | Navigation error rate, permission errors, negative feedback, load time | Alerts to unacceptable side effects |
| **Delivery quality** | Post-release defects, failed tests, incident recovery time | Ensures reliable software operation |
| **Workflow** | WIP, cycle time, throughput, work item age | Exposes bottlenecks in building increments |
| **Long-term impact** | Course completion rate, satisfaction, retention | Checks whether value persists sustainably |

Metrics need clear definitions. Example:

~~~text
7-day lesson-two open rate
= Unique learners completing lesson 1 and opening lesson 2 within 7 days
  / Unique learners completing lesson 1 and eligible for lesson 2
~~~

Use consistent timeframes and eligibility populations. If a course has only one lesson or a learner lacks access to lesson two, exclude them from the denominator. Check whether events duplicate when learners switch devices or refresh pages.

**Read data in context:** higher button clicks may reflect greater prominence without improving actual learning. Higher lesson completion could come from content edits, exam seasons, or new learner cohorts. Causal claims require properly designed and evaluated tests; otherwise, treat figures as observed signals.

### Avoid Turning Measurement Tools into Flawed Targets

- **Completed stories** reflect work output, not user benefit automatically.
- **Velocity** in Scrum, if story points are used, supports internal team forecasting; it is not a measure of value or a basis to compare productivity across teams.
- **Cycle time** helps locate bottlenecks and improve flow; shorter times do not justify skipping tests or slicing stories into valueless fragments.
- **Interaction counts** are not "more is always better": needing five clicks to open a lesson signals poor experience.

## 8. Organizing Collaboration Across Product, Design, and Engineering

For discovery and delivery to reinforce each other, clarify decision ownership and collaboration habits. A team may sustain regular coordination among **a product lead, a UX researcher/designer, and an engineering representative**. This is a common arrangement, not a mandatory role set for every framework.

| Question | Ownership to clarify | Cross-functional contribution |
| --- | --- | --- |
| Which problem deserves solving first? | Product Owner or product strategy lead | Research, data, engineering, operations supply evidence and risks |
| What do users actually do? | UX research/design collaborating with the team | Engineering and QA join observations to avoid misinterpretation |
| Which solution is worth testing? | Team proposes options; product owner decides value priority | Design tests usability; engineering checks feasibility |
| How to build and operate? | Builders decide implementation within shared constraints | Product clarifies criteria; security/ops verify requirements |
| What evidence suffices to continue? | Decision owner sets risk-appropriate thresholds | Whole team challenges data, impacts, and fallbacks |

In **Scrum**, the Product Owner is accountable for maximizing value and managing the Product Backlog; Developers are accountable for creating an Increment meeting the Definition of Done; the Scrum Master supports Scrum effectiveness. Scrum prescribes no separate mandatory discovery phase. Teams weave discovery work into regular cadence, align with the Sprint Goal, and adapt the backlog as new knowledge emerges.

In **Kanban**, teams visualize both discovery and delivery work if that helps expose bottlenecks, while avoiding turning a "Discovery" column into an endless dumping ground for undecided ideas. Different work types can be governed with explicit policies, WIP limits, and replenishment cadences.

In **XP**, engineering practices like test-first where appropriate, continuous integration, refactoring, and pairing help turn chosen hypotheses into quickly testable software with low accumulated risk. Strong engineering combined with discovery keeps the team able to pivot as feedback shifts.

### An Illustrative Weekly Cadence

The cadence below is merely an example to adapt by team size and product type:

1. **Start of week:** review outcomes and product signals; select the most important hypothesis/risk to learn about.
2. **During week:** observe or interview users; test concepts; delivery completes well-refined slices; proactively flag new uncertainties.
3. **Upon findings:** update options, refine stories and acceptance criteria; drop or split ideas that no longer fit.
4. **Upon increment readiness:** demonstrate, test, release appropriately, collect metrics, and support users.
5. **End of suitable cycle:** inspect both outcomes and workflow; pick one measurable process improvement.

Avoid turning this into rigid meetings without decisions. More important than meeting cadence is **a short path from new information to accountable change**.

## 9. Managing the Backlog to Prioritize Learning and Value

An effective Product Backlog makes **the reason for priority** clear, not merely "High/Medium/Low." When reviewing a candidate item, ask:

1. Which product goal or user outcome does it serve?
2. How strong is existing evidence for the need and solution?
3. What happens if the team does not do it, or does it later?
4. What are the feasibility, security, data, and operational risks?
5. Is there a smaller slice or cheaper test before making a major commitment?
6. Who must collaborate, and what are the completion conditions?

Exploratory ideas can live in an **opportunity backlog / hypothesis list**, while the Product Backlog focuses on ordered product work supporting goals. This is an optional organization style; two separate ticketing systems are not required. What matters is distinguishing **untested ideas**, **discovery work to execute**, and **increments clear enough for development**.

A research item has a useful output when it answers a specific question. Example: "Investigate why learners do not return after lesson one via 6–8 observation/interview sessions and funnel data; summarize remaining hypotheses with confidence levels." Session counts are illustrative and do not guarantee statistical representativeness; sample and method must match the question.

### When Is a Story Ready for Delivery?

Agile does not require knowing every detail upfront. Still, teams generally need enough clarity to begin confidently:

- Understand users, desired outcome, and primary acceptance criteria.
- Small enough scope to build, test, and integrate.
- Awareness of key safety, business, and dependency constraints.
- A plan to resolve open questions during execution.
- Clear Definition of Done checks and post-release signal measurement.

If a core need assumption is very weak, prioritize a quick validation check first. If a technical risk is unclear yet solvable via a short spike, run the spike to lower uncertainty. Never require over-detailed docs before starting any story; equally, never excuse large unvalidated bets as "build first and see."

## 10. Mistakes That Disconnect Discovery from Delivery

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| **Discovery happens once at project start** | Stale assumptions persist even as behavior and markets shift | Maintain ongoing observation and adaptation after new evidence |
| **Researchers hand off docs and leave** | Builders lack context, misread motivations and edge cases | Co-participate in interviews, option reviews, and product feedback |
| **Equating interviews with value validation** | Users say they like it yet may never use it | Pair spoken feedback with observed behavior and post-release metrics |
| **Optimizing only velocity and story count** | Shipping more features may still fail to help users | Track outcomes, quality, and flow metrics together |
| **Scaling solutions before testing risky assumptions** | High rework cost when poor fit is discovered | Test prototypes, spikes, or controlled vertical slices first |
| **Presenting prototypes as finished products** | Misjudges operations, data, and integration effort | State test purpose, fidelity level, and evidence limits explicitly |
| **Turning every research idea into a backlog commitment** | Team has no room to learn and reprioritize | Label hypotheses clearly; drop options that lose value |
| **A/B testing everything despite low traffic** | Noisy data, unfounded conclusions | Match method to question, sample size, and risk; use qualitative research where sensible |
| **Measuring positive impacts while ignoring harms** | Lifting one metric while causing bugs, annoyance, or privacy breaches | Define guardrails and stop conditions beforehand |
| **Gathering feedback without changing decisions** | Discovery becomes performative theater | Record conclusions, decision owner, actions, and review date |

## 11. Practice Exercise: Designing a Discovery–Delivery Loop

**Scenario:** A coding platform observes many learners viewing the introductory Java course page yet few starting the first lesson. The team receives a suggestion: "Build an AI chatbot to advise newcomers." Currently, it is unclear whether the cause is confusing course choices, cumbersome login steps, overwhelming page text, or uncertainty about course fit.

**Tasks:**

1. Write one **outcome** statement tied to learners rather than a feature name.
2. List at least three **causal hypotheses**, separating observed facts from unknowns.
3. Choose **two low-cost discovery tests** with rationale for each.
4. Propose **one deliverable vertical slice**, including two or three acceptance criteria and one guardrail.
5. Define the **outcome metric**, measurement plan, and decision if signals do not improve.

### A Reference Solution

**Outcome:** Increase the share of eligible newcomers opening the first Java lesson within one day of viewing the course overview page, while ensuring they understand course prerequisites and level.

**Hypotheses:** (a) overview content obscures required prior knowledge; (b) the "Start learning" action lacks visibility; (c) learners worry payment or card details are required despite free lessons. These remain hypotheses to test, not conclusions.

**Discovery:** Observe newcomers performing "Find a suitable Java course and open lesson one" and interview them about recent decisions; pair with funnel data to spot drop-off steps. Include both starters and non-starters in the sample; define "page view," "start learning," and unique-user counting clearly.

**First slice if button visibility proves to be the friction point:** entitled users see a clear start action on the course page and open lesson one in a complete flow. Acceptance criteria: (1) action opens a valid lesson; (2) permissions are enforced server-side; (3) status and errors appear clearly when unavailable. Guardrail: no increase in lesson-open failures or unauthorized access.

**Outcome measurement:** unique users opening lesson one within one day / unique eligible users viewing the course page in the same cohort. Also observe study duration, level comprehension, and return rate to the next lesson. If button placement fails to yield clear improvement, investigate content and barriers further before building a full chatbot.

This solution makes sense **only if discovery evidence points to** interaction friction. If users mostly struggle to pick a learning path, test path guidance first. A strong answer shows **willingness to adapt options to learnings**, not blindly defending the initial solution.

## 12. Checklist for Integrating Discovery and Delivery

- [ ] Does the team have a **clear outcome** and know who benefits?
- [ ] Are **facts, hypotheses, and unknowns** explicitly separated?
- [ ] Have the **riskiest assumptions** and fitting tests been identified?
- [ ] Were multiple **solution options** considered before picking one?
- [ ] Do product, design, engineering, and testing **share context**?
- [ ] Do discovery findings actually change **Product Backlog order** when warranted?
- [ ] Are stories sliced into **verifiable value slices** with clear acceptance criteria?
- [ ] Does the Increment satisfy **Definition of Done**, security, and quality constraints?
- [ ] Are **rollout, outcome tracking, guardrails, and stop rules** agreed?
- [ ] Does the team make concrete choices to **continue, adjust, investigate further, or stop** based on evidence?
- [ ] Does the team review both **user value** and **internal workflow** to drive continuous improvement?

**Takeaway:** Needs discovery helps the team decide **what is worth building and why**; solution delivery creates **correct, safe, and operable software**; post-delivery validation reveals **what results the solution actually created**. When these three activities continuously exchange evidence and adapt the backlog, Agile moves beyond "shipping lots of features" to **early learning, incremental delivery, and value creation adaptive to change**.
