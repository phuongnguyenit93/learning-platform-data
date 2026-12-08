# Connecting Vision, Roadmap, Release Plan, and Daily Work

A team building an online learning platform might start its workday with many concrete tasks: fixing a progress-saving API, adding an error state on the UI, reviewing a pull request, inspecting learning data, or resolving a login bug. Those tasks only truly make sense if the team understands **which product outcome they serve**.

Imagine the organization states a vision: *"Beginners learning to code can progress steadily through suitable pathways and timely feedback."* Yet in the backlog, the team prioritizes building a multi-color theme customizer because a new request popped up. The technical tasks may finish on time without necessarily bringing the product closer to the vision.

**Adaptive planning** bridges that gap: linking long-term direction with short-term decisions while allowing adjustments when feedback and new information arrive. A plan is not a certain prediction of the future; it is **a structured hypothesis about how to reach a goal and how to learn to revise that hypothesis**.

This lesson belongs to the **Adaptive Planning** chapter of the **AGILE_DEVELOPMENT** module. The module focuses on adaptive software development through early feedback, incremental delivery, and continuous improvement, using practices such as user stories, backlogs, Scrum, Kanban, XP, and workflow metrics. In this lesson, those practices are connected to vision, roadmaps, and release decisions rather than existing as isolated activities.

After this lesson, you can:

- Distinguish **vision, product goal, roadmap, release plan, Product Backlog, short-term plan, and daily work**.
- Trace a specific piece of work back to user outcomes and explain when to drop, defer, or change that work.
- Create a roadmap oriented around **outcomes and hypotheses**, instead of locking a feature list to dates.
- Build a release plan with clearly stated scope, quality conditions, risks, and confidence levels.
- Connect the Sprint Goal, Sprint Backlog, Daily Scrum, or Kanban board to the shared goal without turning them into mechanical reporting tools.
- Use feedback, throughput, cycle time, WIP, and quality data to update forecasts and priorities.
- Practice a reprioritization scenario while keeping transparency with stakeholders.

## 1. Planning Layers Answer Different Questions

An effective planning system does not necessarily require many documents, but it must answer questions from strategy down to execution.

| Layer | Core Question | Typical Outputs | Relative Stability |
| --- | --- | --- | --- |
| **Product vision** | Why does the product exist, who is served, and what is the desired future? | Short directional statement, market and user context. | Long-term; changes when fundamental direction shifts. |
| **Product goal/outcome** | What is the next important outcome to achieve; how do we know progress? | Product Goal, goal with measurable signals and value hypotheses. | Medium-term; checked against evidence. |
| **Roadmap** | Which major problems or capabilities should be addressed first, next, and why? | Themes, expected outcomes, learning milestones, dependencies. | Directional, though content and order can adapt. |
| **Release plan** | What needs to be ready for which user group, at what time or under what conditions? | Scope forecast, release window, readiness conditions, rollout approach. | More detailed closer to release; still revisited. |
| **Backlog and short-term plan** | Which items are worth doing next and what is the goal of the current work cycle? | Product Backlog, Sprint Goal/Sprint Backlog or work pulled under Kanban policies. | Short-term; clarified, split, and reordered by reality. |
| **Daily work** | Today, what does the team need to finish, coordinate, or unblock to move toward the goal? | Tasks, testing, reviews, deployments, impediment handling, user feedback. | Adjusted frequently based on progress and bottlenecks. |

The timeframes here are relative, **not an Agile rule that roadmaps must span a year or Sprints must be two weeks**.

### An Overarching Principle

> Each layer should answer its own question; lower layers make upper layers concrete, and evidence from lower layers has the authority to change hypotheses at upper layers.

For example, a progress-saving bug discovered today can alter backlog order, release scope, and even the hypothesis that "Continue learning" alone is enough to improve learning outcomes.

### Things Not to Equate

- **Vision is not a feature list.** "Has chat, AI, leaderboard" does not say how users are helped.
- **A roadmap is not a contract committing every feature on exact dates.** It shows options and hypotheses over time; real commitments, if any, must be stated separately.
- **A release plan is not the same as a Sprint Backlog.** A release may span multiple Sprints, or one Sprint may produce multiple Increments.
- **Finished tasks do not mean users received value.** Technical completion, release, and product outcomes must be distinguished.
- **A backlog is not a warehouse of every idea that must be built.** It is an ordered list of work that can be trimmed or changed.

## 2. Flow from Direction to Action and Back Again

The diagram below shows the main relationships. The downward path clarifies what to build; the feedback path prevents continuing to build when assumptions no longer hold.

~~~mermaid
flowchart TD
    A["Vision: what future do users need?"]
    B["Product Goal and outcomes to validate"]
    C["Roadmap: themes, opportunities, relative order"]
    D["Release plan: audience, scope, readiness conditions"]
    E["Backlog: selecting work by value and risk"]
    F["Sprint Goal / Kanban pull policies"]
    G["Daily work: build, test, review, coordinate"]
    H["Done Increment; release when appropriate"]
    I["User feedback, quality, and workflow metrics"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -->|"Adjust strategy with evidence"| B
    I -->|"Revisit options and forecasts"| C
    I -->|"Change scope or release timing"| D
    I -->|"Reorder and clarify requirements"| E
~~~

The diagram is a thinking model, **not a rigid process forcing every request through nine approval gates**. In practice:

- A security incident needing immediate action can enter an urgent lane without waiting for a full roadmap update.
- A team that already understands a need well can build and finish a small slice immediately while measuring impact.
- A prototype experiment can supply data to reshape the roadmap before a full product feature exists.
- Backlog and roadmap are often discussed in parallel; product leads do not need to update every document after every small tweak.

What must be preserved is a **two-way explanation path**: why this work is worth doing, and how what is learned from it affects the plan.

## 3. Starting with Vision and Product Goal

### 3.1. Vision Oriented Toward Users and Value

A useful vision typically answers:

1. **Who** is the primary user group or beneficiary?
2. **Which problem** is worth solving and why?
3. **What desired experience or outcome** are we aiming for?
4. **Which boundaries, positioning, or differentiators** keep the team from trying to do everything?

Unclear example:

> "Build a modern learning platform with AI, gamification, and reporting."

This lists technology and feature choices without saying which learner obstacle is solved.

A better phrasing:

> "Help self-taught Java beginners study consistently, understand their progress, and get feedback early enough to overcome hard parts without losing direction."

This phrasing does not lock the product into a specific tool. The team can still consider AI or gamification **if evidence shows they help learners achieve results**.

### 3.2. Product Goal Turns Direction into a Closer Target

In Scrum, the **Product Goal** describes a future state of the product the Scrum Team works toward and serves as the commitment of the Product Backlog. It creates a longer-term target for choosing work. Teams can pair a Product Goal with **outcome metrics** to evaluate progress, though metrics alone do not replace describing the goal.

Example:

> **Illustrative Product Goal:** Java beginners can progress through an introductory path and independently continue studying in their early weeks, with a reliable progress-tracking experience.

Observable signals can include:

- Rate of sign-ups starting the first lesson.
- Rate of returning to study after one week.
- Rate of completing the second lesson or a meaningful learning milestone.
- Feedback on finding the next lesson or restoring study position.

When setting numeric targets, you need baseline data and agreed measurement criteria. For instance, suppose baseline data shows **28 out of 100** learners in a cohort complete lesson two in week one; the team might set an **experimental target** to improve to 40 out of 100 next phase. These numbers are **illustrative examples**, not Agile benchmarks or guaranteed forecasts.

### 3.3. Distinguishing Output and Outcome

| Type | Example | What It Tells You |
| --- | --- | --- |
| **Output** | A "Continue learning" button; three videos; progress-save API. | What the team built or supplied. |
| **Outcome** | Learners return more easily, spend less time searching for lessons, and complete key learning steps more reliably. | Whether user behavior or condition changed in the desired direction. |
| **Broad impact** | More learners retain knowledge and achieve training goals. | Longer-term value, potentially shaped by many factors outside software. |

Do not treat every metric shift as the result of a single feature. Return rates are also affected by content, schedules, user acquisition sources, and other conditions. When possible, combine quantitative data, qualitative feedback, and appropriate experiments to understand causes.

## 4. Roadmap: Guiding Options Without Locking the Future

A **product roadmap** communicates where the product is expected to head and why. It is usually most helpful when presenting **problems, outcomes, or capabilities to achieve**, alongside hypotheses, constraints, and confidence levels.

### 4.1. An Outcome-Oriented Roadmap

With the vision of supporting Java beginners, an illustrative roadmap might look like:

| Horizon | Theme / Problem | Expected Outcome | How to Learn & Transition Conditions |
| --- | --- | --- | --- |
| **Now – Focusing** | Help learners return to the exact lesson in progress. | Less effort finding lessons; progress saved reliably. | Test "Continue learning" flow for target learners; inspect return behavior. |
| **Next – Likely next** | Help learners know how well they understand. | Early feedback after each knowledge block. | Observe whether learners use exercise results to pick next steps. |
| **Later – Hypothesis to explore** | Personalize study recommendations. | Suggestions tailored to individual obstacles. | Invest deeply only when data evidence and demand are clear enough. |

**Now / Next / Later** is one way to express a roadmap, not a Scrum requirement. Teams can also organize roadmaps by quarter, phase, or dependency milestones—as long as confidence levels are communicated clearly.

### 4.2. What to Record on a Roadmap

- **Expected outcomes:** how will users or the business benefit?
- **Key hypotheses:** what is still unknown and needs verification?
- **Learning milestones:** which demos, trials, or data help the team decide?
- **Major dependencies:** integrations, data, regulations, partners, or other teams.
- **Resource limits:** team capacity and non-negotiable commitments.
- **Confidence level:** exploring, projected, committed to specific scope.

A roadmap can include target dates when real coordination is needed. What matters is **not attaching false-precision dates to items with unclear solutions**. If a mandatory deadline exists, make explicit what is fixed and what can adjust.

### 4.3. Roadmaps Should Hold Options, Not Just Features

If the theme "early feedback after exercises" could be solved with simple automated hints, instructor guidance, or AI suggestions, the team does not need to commit to one solution upfront. Evidence from trials helps decide **how to achieve the outcome**, avoiding turning the roadmap into an un-droppable list of technical ideas.

## 5. Release Plan: Turning Intent into Conditional Forecasts

A **release plan** answers **which users** will receive **which part** of the product, by **what milestone or condition**, and what preparation is needed for a reliable release.

In Agile, a release plan is typically an **updated forecast**, not a signed immutable document. It can support internal communication, marketing/support coordination, contractual obligations, or operational readiness.

### 5.1. Distinguishing Commonly Confused Concepts

| Concept | Meaning | Must Not Automatically Infer |
| --- | --- | --- |
| **Increment** | An integrated, usable stepping stone toward the Product Goal that meets the Definition of Done in Scrum. | Already open to all users. |
| **Build/deployment** | Software packaged or placed onto a runtime environment. | Users can already see/interact with the feature. |
| **Release** | Proactively making a product capability accessible to a target user audience. | The feature has definitely created value or achieved business goals. |
| **Release plan** | Projected scope, audience, conditions, and release execution approach. | Every detail and date is guaranteed regardless of new information. |

A system can be **deployed** first with the feature kept off behind a feature flag, then **released** only to a trial group. Either way, software put into use must satisfy required quality, access-control, and operational conditions.

In Scrum, the **Sprint Review is not a mandatory approval gate before each release**. Teams can create multiple Increments within a Sprint and release whenever appropriate.

### 5.2. Three Plan Patterns by Constraint

| Situation | Relatively Fixed Part | Part That Should Adapt |
| --- | --- | --- |
| Fixed-date launch event. | Date, safety conditions, core experience must work. | Secondary feature scope, customization depth, and phased rollout method. |
| Need user outcomes before expanding. | Expected outcomes and validation criteria. | Expansion date, specific solution, number of slices to build. |
| Mandatory regulation or integration. | Compliance requirements and confirmed external milestones. | Work organization, implementation order, and optional additions. |

The key rule is **do not simultaneously fix full scope, exact date, and constant resources while high uncertainty remains**, then resolve the tension by cutting testing or hiding risks. Present trade-offs transparently and negotiate what can change.

### 5.3. Release Readiness Conditions

A useful release plan looks beyond listing stories to check:

- **Value and scope:** which users must perform which tasks immediately after release?
- **Quality:** do relevant Increments meet DoD and acceptance criteria?
- **Safety:** have personal data, permissions, transactions, compliance, and security been checked properly?
- **Operations:** are error monitoring, support staff, incident procedures, and rollback options in place?
- **Communication:** are users, support teams, and stakeholders appropriately informed?
- **Feedback:** post-release, which signals are measured and who decides whether to expand?

Phased rollouts or feature flags can limit blast radius, but they **do not replace** necessary safety conditions.

## 6. From Roadmap and Release Plan to the Product Backlog

The **Backlog** is where the team turns goals into **ordered work options**. It should keep a link to product outcomes without forcing every technical task into a complex traceability matrix.

### 6.1. An Illustrative Linkage Chain

~~~mermaid
flowchart TD
    V["Vision: Java learners progress steadily"]
    PG["Product Goal: help beginners resume and finish intro path"]
    R["Roadmap theme: return easily to paused lesson"]
    RL["Trial release goal: learners resume video reliably"]
    P1["PBI A: save and restore position on one device"]
    P2["PBI B: clear Continue learning entry point"]
    P3["PBI C: track valid usage signals"]
    SG["Sprint Goal: allow resuming lesson upon return"]
    T["Tasks: connect UI, process data, test, and review"]
    V --> PG --> R --> RL
    RL --> P1
    RL --> P2
    RL --> P3
    P1 --> SG
    P2 --> SG
    SG --> T
~~~

**PBI** stands for *Product Backlog Item*, an entry in the Product Backlog. "Epic," "initiative," and "user story" are common ways to describe or group work, not mandatory artifact types defined by Scrum.

### 6.2. The Backlog Should Reflect Value and Hypotheses

Example backlog group:

| Item | Beneficiary / Outcome | Why Prioritized Now | How to Verify |
| --- | --- | --- | --- |
| **PBI-01: Restore playback position** | Learners avoid hunting for where they stopped in the video. | Directly tied to observed friction. | Behavior tests and user trials. |
| **PBI-02: "Continue learning" entry** | Learners easily find their paused lesson. | Data recovery alone is not enough if entry is hard to find. | Test findability and measure continuation clicks. |
| **PBI-03: Monitor progress-save errors** | Team catches failures before many users are affected. | Operational condition and trial learning. | Suitable logs/metrics without leaking private data. |
| **PBI-04: Cross-device sync** | Users switching devices still continue studying. | Potential value; need to check how many actually switch devices. | Demand research; decide before heavy build. |
| **PBI-05: Leaderboard** | May boost engagement, but hypothesis is weak. | Does not clearly address video resumption problem. | Defer; research separately when justified. |

Being in the backlog does not mean an item must be built. The Product Owner can reorder, clarify, add, or drop items based on goals and feedback. Developers and related specialists should contribute information on feasibility, risks, dependencies, and incremental slicing.

### 6.3. User Stories Are Communication Tools, Not Task Lists

An illustrative user story:

> **As** a learner who partially watched a video, **I want** to reopen it at the latest saved position, **so that** I can continue without scrubbing through content again.

Acceptance criteria might include:

~~~gherkin
Feature: Continue video learning

Scenario: Restore saved position
  Given the learner is logged in and has access to "Lesson A"
  And position 06:20 has been successfully saved for the learner
  When the learner reopens "Lesson A"
  Then the video can resume at the saved position within agreed tolerance

Scenario: No saved progress yet
  Given the learner has access to "Lesson A"
  And no progress has been saved for this lesson
  When the learner opens "Lesson A"
  Then the video starts from the beginning
  And no false confirmation of restored progress is shown

Scenario: Unauthorized access
  Given a person lacks permission to view another learner's progress data
  When that person requests the other learner's progress data
  Then the system denies access per policy
  And does not disclose private progress
~~~

A story describes **user behavior**. Data design, APIs, UI, testing, security, and deployment are **tasks to finish the story**, not automatically separate user stories just because they belong to different technical layers.

A sufficiently small vertical slice should yield a verifiable end-to-end result. When a story meets DoD, the team can produce a usable Increment instead of multiple "code-complete" components that do not yet run together.

## 7. Connecting to Scrum: From Product Goal to Daily Scrum

Scrum has concepts especially helpful for linking strategy and execution. **Roadmaps and release plans are not mandatory Scrum artifacts**, yet they can support the Product Goal and Product Backlog.

### 7.1. Levels of Accountability and Commitments

| Scrum Component | Role in the Planning Chain |
| --- | --- |
| **Product Goal** | Long-term target for the Scrum Team; commitment of the Product Backlog. |
| **Product Backlog** | Ordered list of work needed to improve the product, reflecting current learning and priorities. |
| **Sprint Goal** | Single cohesive objective for the Sprint; gives reason and direction for selected Product Backlog Items. |
| **Sprint Backlog** | Sprint Goal, selected Product Backlog Items, and Developers' plan to turn them into an Increment. |
| **Definition of Done** | Description of quality and completion state of the Increment; ensures what is produced is usable. |
| **Increment** | Stepping stone integrated with previous Increments and meeting DoD; multiple Increments can be created in a Sprint. |

### 7.2. Role of Scrum Events

**Sprint Planning:** The Scrum Team discusses why the Sprint is valuable, crafts the Sprint Goal, and creates a plan. A good Sprint Goal describes a shared outcome, not simply "finish 12 tickets."

Example:

> "Learners can leave a video and resume from their saved position upon return, within the defined trial scope."

**Daily Scrum:** Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog for the next workday. This is a conversation to **coordinate toward the goal**, not a turn-by-turn productivity status report to management.

Useful questions include:

- Does the save/read progress flow work end-to-end yet?
- Are there integration bottlenecks putting the Sprint Goal at risk?
- Who needs to coordinate today on permission testing and error states?
- What should we finish before taking on new items?

**Sprint Review:** The Scrum Team and stakeholders inspect Sprint results and discuss next steps, potentially adapting the Product Backlog based on feedback.

**Sprint Retrospective:** The Scrum Team examines collaboration, quality, and effectiveness, then selects improvements to increase its ability to deliver Increments.

### 7.3. Adapting the Plan During a Sprint

The Sprint Goal is the committed direction, while **plan details and work scope can be adjusted by Developers as more is learned**, discussing impacts with the Product Owner when needed. Never pretend items can be cut unconditionally: quality requirements and the Definition of Done must still be met.

If evidence shows the Sprint Goal has become obsolete, Scrum provides Sprint cancellation decided by the Product Owner. That is an exception when warranted, not a default response to every new request.

## 8. Connecting to Kanban: From Goals to Workflow

Not every team organizes by Sprints. In **Kanban**, teams can keep the same vision, goals, roadmap, release plan, and backlog, while selecting work according to flow policies and available capacity.

An illustrative board:

~~~text
Ready (prioritized) -> In progress -> Review -> Verify -> Done
                         WIP <= 3     WIP <= 2
~~~

WIP limits in the example are illustrative numbers only. Teams must decide suitable limits using data and real coordination capability.

### 8.1. Keep Goals Visible Right on the Work Board

The board should make clear **which work serves the current theme**, which items are operational bugs, which are waiting on decisions, and why they matter. Columns do not need strategic layer names; concise links or tags can trace items back to relevant outcomes.

For example, if the trial release is waiting on stable progress saving, the team can focus on finishing items in Review/Verify before pulling an unurgent UI customization story.

### 8.2. Use Flow Metrics to Check Delivery Capability

- **Lead time:** elapsed time from when a request is logged to completion, per agreed start/end boundaries.
- **Cycle time:** time from when work begins to when it finishes.
- **Throughput:** number of items completed per unit of time.
- **WIP:** number of items started but not yet completed.
- **Work item age:** age of an open item, helpful for spotting work at risk of dragging out.

Metrics do not decide the roadmap on their own. They show **how stable the execution flow is** so forecasts and bottleneck interventions can be made responsibly.

### 8.3. Scrum and Kanban Can Be Combined

A Scrum Team can use Kanban flow-management techniques to improve predictability within a Sprint. Conversely, a Kanban team can set goal and release review cadences without adopting all Scrum events.

The common thread is **creating transparency, observing reality, and changing plans based on evidence**, rather than picking a methodology label and performing mechanical rituals.

## 9. How Should Daily Work Connect to Goals?

The most useful planning layer is the one that helps the team **choose the right next action**.

### 9.1. Every Task Should Answer "Why Now?"

An example task:

> "Add access permission checks in the progress-reading API."

If asked why this is needed today, the implementer can explain:

> "PBI-01 requires learners to restore progress safely. If the API leaks another account's progress, the story fails acceptance criteria and the Increment fails DoD, so it cannot be opened for learner trials."

The link from **task → PBI → Sprint Goal or release goal → Product Goal** clarifies the meaning of technical work not directly visible in the UI.

### 9.2. Between Two Tasks, Choose by Goal Impact and Flow

Suppose the team can either:

- Start designing extra profile avatars.
- Or help test the failing progress-save edge case currently blocking the trial release.

If the current goal is giving learners reliable "Continue learning," testing and finishing the in-progress story usually takes priority. However, a newly surfaced urgent incident could invert that order; the team must inform stakeholders why priorities changed.

### 9.3. Do Not Turn Traceability into Heavy Bureaucracy

Teams do not need 20 metadata fields on every task. They can start with:

- A clearly visible current goal for the team.
- Links from PBIs to the goal/outcome they support.
- Acceptance criteria and DoD clear enough to verify Done.
- Brief notes of key decisions and dependencies.
- Clear policies when work is blocked or urgent work arrives.

The aim is for **everyone to know why work is chosen and when to pivot**, not to produce more paperwork than useful decisions.

## 10. End-to-End Example: Six Weeks Improving the Java Learning Journey

Suppose a team has **six weeks to experiment** on improving learner return rates. All timelines, sizes, and numbers below are **hypothetical assumptions for learning**, not confirmed schedules or results of a real product.

### 10.1. Vision and Product Goal Layer

**Vision:** Java beginners can follow a path, know the next step, and progress steadily.

**Illustrative Product Goal:** Introductory learners can resume paused lessons and reach the initial milestones of the path reliably.

**Hypothesis to test:** Difficulty finding the lesson and saved playback position is a significant reason learners do not return.

**Success signals:** learners resume lessons quickly, progress restores accurately, and return or lesson-completion rates improve under agreed measurement methods.

### 10.2. Roadmap Layer

| Horizon | Focus | Rationale | Still Unknown |
| --- | --- | --- | --- |
| **Now** | Save and restore lesson position; clear "Continue learning" path. | Hypothesis about return-to-lesson friction. | Will learners actually use the feature regularly? |
| **Next** | Post-exercise feedback, next-step prompts. | May help learners continue after finishing a segment. | What feedback helps without feeling annoying? |
| **Later** | Personalized path recommendations. | Potential value, requires data and demand understanding. | Is there enough evidence to justify complex design? |

The roadmap does not promise "Later will finish in week six." It only describes what the team may prioritize **after learning from Now**.

### 10.3. Release Plan Layer

| Release Option | Projected Scope | Audience | Conditions Before Opening |
| --- | --- | --- | --- |
| **R1 – Controlled trial** | Resume video at saved position, clear error states, right permissions; track required signals. | A suitable learner cohort informed of trial limits. | Related PBIs meet DoD; learning flow works; data protected; support and rollback ready. |
| **R2 – Conditional expansion** | Improve "Continue learning" entry, fix friction found in R1; possibly add early-feedback exercises. | Larger group when results and operations allow. | R1 evidence reliable enough, severe bugs resolved, support capacity adequate. |

R1's window may be projected for an early part of the six weeks, yet **an exact date should not be announced before assessing capacity and dependencies**. If the system is unsafe or fails DoD, the team adjusts scope or schedule rather than skipping quality.

### 10.4. Backlog and Short-Term Planning Layer

The team splits into end-to-end slices:

| ID | Product Backlog Item | Evidence of Completion | Relation to R1 |
| --- | --- | --- | --- |
| **PBI-01** | Learner reopens video at saved position. | Demo, tests verifying accuracy and key edge cases. | Core. |
| **PBI-02** | Learner finds paused lesson from a prominent spot. | Verify navigation, permissions, empty state. | Needed for trial experience. |
| **PBI-03** | Team detects when saving progress fails and handles it. | Verify error observability and support handling. | Operational condition. |
| **PBI-04** | Learner continues on another device. | Cross-device flow and conflict handling tested. | Not yet mandatory; keep researching. |
| **PBI-05** | Learner gets ML-based next-lesson recommendations. | No clear hypothesis yet. | Not in R1. |

A **Sprint Goal** for a Scrum team could be:

> "Complete the capability to resume an active video on the same account, from UI to data, meeting quality requirements for a controlled trial."

It is not mandatory to take all of PBI-01, 02, and 03 if Sprint capacity is insufficient; Developers assess feasible scope, dependencies, and DoD conditions. A release plan may span multiple Sprints.

A Kanban team can use the same PBIs and R1 goal, pulling one slice at a time based on priority and WIP policies.

### 10.5. Daily Work Layer

Today, the team observes PBI-01 has UI and API code, yet lacks progress-save error testing and authorization checks. A sound decision may be **finishing PBI-01 first** before opening several other stories simultaneously.

A brief coordination chat:

> "The goal is for R1 to resume lessons safely. Right now PBI-01 is still blocked on error-state tests. Today let's finish those cases together and integrate them; only after that will we see if we have capacity to pull PBI-02."

Thus, information from the vision does not sit only on strategy slides; it **shapes what gets picked and finished today**.

### 10.6. Feedback Can Change the Roadmap

Suppose when R1 opens to the trial group, most testers restore progress successfully yet few return to study. Interviews suggest many drop off because lessons are too long, not because locating positions was hard.

Reasonable adaptive decisions might be:

1. Do not immediately expand cross-device sync features.
2. Explore splitting content into shorter segments with post-lesson feedback.
3. Adjust the roadmap: raise the content-experience theme higher.
4. Update the Product Backlog and R2 forecast.
5. Explain to stakeholders that the **learners continuing to study** goal is unchanged, while the solution hypothesis changed due to feedback.

A good plan does not "fail" just because the roadmap changes. **A bigger failure is continuing to build on old assumptions despite contrary evidence.**

## 11. Forecasting Releases with Data, Not False Certainty

Release planning needs enough information for coordination, yet the future remains uncertain. Instead of "committing to exactly 12 stories in 2 weeks," teams can provide **conditional forecasts** from historical data and current complexity.

### 11.1. Simple Throughput Example

Suppose over the past four weeks a team completed items of relatively uniform scope:

| Week | Completed Items |
| --- | ---: |
| 1 | 3 |
| 2 | 5 |
| 3 | 4 |
| 4 | 6 |
| **Total** | **18** |

Illustrative average throughput:

\[
\frac{3+5+4+6}{4}=4{,}5\ \text{items/week}
\]

If the backlog for a release scope has **12 similar items**, the simple calculation \(12/4{,}5 \approx 2{,}7\) weeks is only a **rough estimate** under unchanged conditions. Looking at sample weeks ranging from 3 to 6 items/week suggests a reference range of **about 2–4 weeks** to finish 12 items—**not a statistical confidence interval or a release-date promise**.

Reasons for caution:

- Only four weeks of data; small sample and possibly unrepresentative.
- Items may vary greatly in size, dependencies, and risk.
- Release tasks like operational checks, support, and compliance might not be inside that item set.
- Leave, incidents, and shifting priorities can affect capacity.
- If the team changes how stories are split, item-count throughput becomes hard to compare.

With solid enough data and an important forecasting need, teams can use **Monte Carlo simulation from historical throughput/cycle time distributions** to estimate completion probabilities across milestones. That still depends on assumptions and data quality; do not offer gut-feel confidence percentages.

### 11.2. Reliability Decreases Further Out

A pragmatic planning rule:

- **Near-term:** stories are clearer; dependencies and acceptance criteria are more concrete.
- **Medium-term:** themes and outcome groups are clear; scope remains adjustable.
- **Long-term:** prioritize describing opportunities, hypotheses, boundaries, and conditions needing research.

This is **rolling-wave planning**: do not invest equal detail across every point in time. Requirements with long-term risks or dependencies still need early investigation.

### 11.3. Do Not Use Velocity as a Cross-Team Promise

In Scrum, some teams use **velocity/story points** for internal forecasting. Story points are relative estimates defined by the team itself; they are not units of user value or individual productivity. Do not compare velocity across two teams as if it were a standard unit, or pressure teams to inflate points to prove efficiency.

Good forecasts clearly state **assumptions, scope, quality conditions, data used, and update timing**.

## 12. When Plans Change: Managing Trade-offs Responsibly

Adaptive planning needs a clear mechanism to process new information. Otherwise, "Agile embraces change" can be misread as "anyone can add work anytime."

### 12.1. Five Questions When a New Request Arrives

1. **What just changed?** Customer data, an incident, a regulation, a market opportunity, or just an idea?
2. **Which goal is affected?** Product Goal, release milestone, Sprint Goal, or quality standard?
3. **How urgent and risky is it?** Are there mandatory safety, data, or external commitments?
4. **If done now, what must change?** Other scope, backlog order, release timing, resources, or cost?
5. **Who decides and who needs to know?** Product Owner, Developers, operations, security, stakeholders?

### 12.2. Reprioritization Scenario

While preparing R1 "Continue learning," the business unit requests adding a learner leaderboard for a showcase. Simultaneously, QA discovers a case where a user can read another account's progress.

There are three distinct handling tracks:

- **Access-control vulnerability:** must assess severity and fix per safety standards; R1 should not release related features until necessary conditions are met.
- **Leaderboard:** Product Owner investigates real value and urgency, weighing against the Product Goal and Product Backlog order.
- **R1 plan:** team evaluates impact, updates forecasts, and communicates new scope or milestones if needed.

Not everything is settled by voting. Mandatory requirements need proper controls; product value choices need clear prioritization accountability; engineering and delivery capacity require meaningful participation from Developers.

### 12.3. Negotiating "Date – Scope – Resources – Quality"

A responsible phrasing:

> "We can keep the projected launch window if we deliver only the core flow that already meets DoD and move the leaderboard to later evaluation. If both are mandatory on the same day, we must revisit resources, risks, and feasibility; we will not drop access-control checks to hit the milestone."

This is **transparent trade-off management**, not rejecting change. Stakeholders see the options rather than receiving an unfounded promise.

## 13. Managing Dependencies, Risks, and Invisible Work

Plans from vision to daily work often break at tasks not visible in demos.

### 13.1. Dependencies

For example, "Continue learning" needs the video service to supply playback position, the database to persist progress, and the auth system to enforce permissions.

The team should clarify:

- Is the dependency **within the team** or requiring another team/partner?
- Are interface contracts, data formats, and response deadlines clear?
- Can we test early with a vertical slice or bounded mock to surface risks?
- If the dependency slips, is there a fallback or smaller scope?

Release plans should reflect dependencies that can shift milestones, rather than assuming every party delivers on time.

### 13.2. Quality and Operational Work

Work like code reviews, automated testing, error observability, data consistency handling, backups, authorization, and support readiness are **part of delivering a reliable product**. They do not become "non-value work" just because users do not see them directly.

In XP, **TDD, continuous integration, refactoring, and simple design** help teams change software quickly while preserving quality. If severe technical debt accumulates, roadmap forecasts lose reliability as bugs and rework climb.

### 13.3. Risks and Stop Conditions

An adaptive plan should know when to:

- **Stop:** value hypothesis unsupported, risks exceed acceptable bounds.
- **Pause:** insufficient evidence, dependencies unready.
- **Narrow:** keep core outcome, drop unneeded variants.
- **Expand:** data and operational capacity allow.
- **Pivot:** real user problem differs from initial assumptions.

These choices should be documented just enough so stakeholders understand **why the plan changed**.

## 14. Setting an Inspection and Adaptation Cadence

Teams do not need to update every planning layer daily. A helpful approach is matching **review cadence to the rate at which evidence emerges**.

| Suggested Cadence | What to Inspect | Typical Participants |
| --- | --- | --- |
| **Daily or when bottlenecked** | Which work blocks short-term goals? What coordination is needed to finish? | People doing the work; Developers in Daily Scrum if using Scrum. |
| **Per Sprint or suitable review cadence** | Did the Increment meet DoD? How is the short-term goal progressing? Reorder backlog? | Scrum Team/stakeholders at appropriate events; or Kanban team. |
| **Before each release decision** | Are scope, quality, safety, operations, and feedback ready? | Product, engineering, operations, and relevant specialists. |
| **When outcome data or major changes arrive** | Does the roadmap still solve the right problem? Which hypotheses were disproven? | Product Owner, stakeholders, and specialist groups. |
| **On the organization's strategic cadence** | Do vision and Product Goal still fit needs? | Product direction owners and required participants. |

These are suggestions, **not a mandatory meeting calendar**. Some teams need monthly roadmap reviews; others align around trial milestones. If an urgent situation arises, do not wait for a scheduled meeting to act.

### Questions Used Across All Inspections

- **Why:** which user/goal does this serve?
- **What did we learn:** what new evidence changes assumptions?
- **What is blocking:** dependencies, bugs, or unclear decisions?
- **What is the next smallest valuable slice:** can it be delivered safely and verified?
- **Who decides and who must be informed:** what are the authority, accountability, and next review checkpoint?

## 15. Roles and Responsibilities So Planning Stays Connected

Role names vary across organizations. In Scrum, several accountabilities are clearly described; outside Scrum, organizations should clarify equivalent decision-makers.

| Role / Accountability | Key Contribution |
| --- | --- |
| **Product leadership / business unit** | Supplies strategic context, market needs, constraints, and investment levels. |
| **Product Owner (in Scrum)** | Accountable for maximizing product value, developing and communicating the Product Goal, and effective Product Backlog management including ordering items. |
| **Developers (in Scrum)** | Choose how to build, plan the Sprint, adapt the Sprint Backlog, and create quality Increments meeting DoD. |
| **Scrum Master (in Scrum)** | Helps the Scrum Team and organization apply Scrum effectively, improving collaboration and removing impediments. |
| **Users / stakeholders** | Give feedback on needs, outcomes, value; provide real requirements and limits. |
| **Operations, safety, security, data specialists...** | Clarify quality constraints, risk levels, support requirements, and release readiness. |

**Do not turn the Product Owner into the person making technical implementation choices for Developers**, nor treat Developers as ticket-takers excluded from value discussions. Adaptive planning requires genuine collaboration between people who understand needs and people who understand how to build.

A **release plan with external commitments** may also require organizational, contractual, or regulatory sign-off. Distinguish that from events and accountabilities defined by Scrum.

## 16. Common Planning Mistakes

| Symptom | Why Harmful | How to Improve |
| --- | --- | --- |
| **Roadmap is a fixed quarterly feature list.** | Hides outcomes and assumptions; hard to pivot when new data arrives. | Show themes, outcomes, and validation milestones; separate projections from commitments. |
| **Daily check-ins only ask "how many tickets finished?".** | Team optimizes volume instead of finishing valuable behavior. | Revisit Sprint Goal/release goal; inspect Done, bottlenecks, and quality. |
| **Marking Done when coding finishes.** | Integration, testing, and ops get pushed to the end. | Apply consistent DoD and acceptance criteria; deliver vertical slices. |
| **Treating the roadmap as an uneditable contract.** | Team keeps building low-value paths or hides risks. | Record hypotheses, review triggers, and transparent update mechanisms. |
| **Constant changes with no stated reason.** | Loss of focus, poor predictability, eroded stakeholder trust. | Use goals and facts to explain reordering; clarify decision authority. |
| **Fixing date, scope, and resources, then cutting testing.** | Quality and safety drop; rework costs climb. | Negotiate scope, communicate confidence, keep mandatory controls. |
| **Creating many horizontal tasks with no end-to-end result.** | Each specialty finishes its piece while the product flow remains unusable. | Slice into small vertical slices with verifiable behavior. |
| **Using velocity as an individual productivity metric.** | Encourages point inflation and lowers transparency. | Measure outcomes, quality, workflow; use metrics only in proper context. |
| **Planning ends once released.** | Misses learning whether the product created real value. | Monitor usage, feedback, and update roadmap/backlog post-release. |
| **Every new request gets pulled straight into the Sprint.** | Sprint Goal and focus break down. | Assess impact, discuss with Product Owner, handle urgent exceptions explicitly. |

## 17. Practice Exercise: Mapping Strategy to Today

You are on a team building an online class-scheduling platform. The organization states the vision:

> "Instructors and learners coordinate schedules smoothly, reduce missed sessions, and clearly see schedule changes."

Initial data suggests learners often miss classes because they do not notice schedule updates. Stakeholders simultaneously propose:

- Show the latest class schedule to learners.
- Send notifications when an instructor changes the schedule.
- Add 20 custom calendar theme colors.
- Build an AI system recommending optimal schedules.
- Log change history and control schedule-editing permissions.
- Export schedules in five formats.
- Create a support page to handle failed notification deliveries.

The team has a short trial phase and must explain what should be done first and what can wait.

### Tasks

1. **Vision and goal:** write a near-term product goal reflecting missed sessions. Choose one or two value signals.
2. **Roadmap:** create three Now/Next/Later themes. Separate target outcomes from candidate features.
3. **Release plan:** propose a small trial release for a limited learner/instructor group; state quality conditions and how feedback will be collected.
4. **Backlog:** choose three or four top-priority PBIs, specifying beneficiary and verification method for each.
5. **Short-term plan:** propose a Sprint Goal or Kanban flow goal; describe a first vertical slice.
6. **Daily:** suppose the team is waiting on permission testing, while someone wants to start the new AI task. Which action should the team prioritize and why?
7. **Adaptation:** if the trial shows notifications arrive reliably yet learners still miss classes due to confusing time zones, how should the roadmap/release plan change?
8. **Forecasting:** the team only has four weeks of throughput data across items of very different sizes. How would you communicate confidence around the release milestone?

### Reference Solution Approach

**Near-term goal:** Learners and instructors see the same active class schedule, and key changes are communicated clearly to reduce sessions missed due to mismatched information.

**Value signals:** rate of learners viewing updated schedules before class and count of sessions missed due to timing misunderstandings. Record actual reasons for absences rather than assuming every absence is a notification bug.

**Roadmap:**

| Horizon | Theme / Outcome | Uncommitted |
| --- | --- | --- |
| **Now** | Accurate schedule display, change history, and stakeholders receive essential updates. | Multi-color UI themes. |
| **Next** | Learners clearly understand times, time zones, and confirm seeing updates. | All notification channels or export formats. |
| **Later** | Optimize schedule selection to fit needs, if evidence supports. | Complex AI models. |

**Trial R1:** One class with clear edit permissions, current-schedule view page, one reliable notification channel, change history, and error-handling support. Open to trial group only when permission tests, time data, and notification status checks meet requirements.

**Priority backlog:** view active schedule, authenticated/authorized schedule edits, change notification, and error monitoring. Items can be sliced end-to-end instead of separate "build all UI / all API / all database."

**Daily:** Finishing permission testing blocking the release goal is more important than starting unvalidated AI work immediately. If another urgent incident arises, assess risk and update priorities transparently.

**When time zones prove to be the issue:** Prioritize clear time-zone display and time confirmation, then recheck results; no need to expand notification channels yet. Adapt the roadmap to the real discovered problem.

**Forecasting:** State a conditional range and limited data source; do not extrapolate exact dates from throughput of differently sized items. Separate mandatory core from deferrable variants.

## 18. Knowledge Self-Check

**Question 1.** A roadmap reads "Month 1: dashboard; month 2: AI; month 3: PDF reports." What key elements are missing if meant as an adaptive roadmap?

**Answer:** Problems, user outcomes, hypotheses, dependencies, and validation conditions are missing; milestones can give the impression of fixed commitments without supporting evidence.

**Question 2.** How do Product Goal and Sprint Goal differ?

**Answer:** Product Goal is the long-term target for the product and the commitment of the Product Backlog in Scrum. Sprint Goal is the cohesive, short-term objective of a Sprint; Sprint work is organized to progress toward it.

**Question 3.** An Increment meets DoD but stays behind an off feature flag. Has it been released to users?

**Answer:** Not necessarily. The Increment is usable and complete; enabling the feature for users is a separate release decision.

**Question 4.** A team closes more tickets yet task-completion rate for users does not rise. Can the roadmap be declared successful?

**Answer:** No. Output and delivery capacity may have changed, but product outcomes and value hypotheses still need examination.

**Question 5.** Why is four-week average throughput insufficient to commit to an exact release date?

**Answer:** Small sample size, varying item sizes, unknown dependencies and risks, and release readiness work can make actual results differ from projections.

**Question 6.** Permission testing is unfinished yet a manager wants to release on schedule. What can change and what should not be skipped?

**Answer:** Feature scope, target audience, or release timing can be revisited; essential quality, security, and access-control checks should not be skipped.

**Question 7.** In Daily Scrum, the team only reads task statuses to the Scrum Master. Are they making good use of this event?

**Answer:** No. Developers should inspect progress toward the Sprint Goal and adapt their plan, especially coordinating to resolve impediments.

**Question 8.** Can a Kanban team without Sprints connect daily work to product vision and release plans?

**Answer:** Yes. The team can use a Product Backlog or equivalent prioritization system, pull policies, WIP limits, review milestones, and feedback loops to stay aligned.

**Question 9.** When feedback shows the initial solution is ineffective, should the feature stay on the roadmap because it was announced earlier?

**Answer:** Not by default. Clarify evidence and real commitments, present alternative options to stakeholders, preserve the value goal, and adjust the solution direction when warranted.

## 19. Key Things to Remember

- **Vision points to "why"; Product Goal describes "what outcome"; roadmap guides "which problem to tackle first"; release plan forecasts "delivered to whom, under what conditions"; backlog and daily work define "what to do next."**
- **Two-way alignment matters more than heavy documentation.** Work should explain the value it serves; real feedback can change upper-level priorities and hypotheses.
- **Roadmaps emphasize outcomes and hypotheses**, not just features by date. External commitments must be distinguished from forecasts.
- **Release plans must cover quality, safety, operations, and post-release learning.** An Increment meeting DoD does not mean already released or value proven.
- **Backlogs and user stories turn goals into verifiable vertical slices.** Technical tasks are means to achieve useful behavior.
- **Scrum uses Product Goal, Sprint Goal, Sprint Backlog, and Increment to create an inspect-and-adapt rhythm**; Kanban uses flow policies, WIP limits, and delivery metrics. They can be combined when fitting.
- **Daily work should prioritize finishing items blocking goals and protecting quality**, rather than starting more new items.
- **Forecasts are conditional.** Throughput, cycle time, and historical data support conversations about delivery capability without making the future certain.
- **When new data emerges, communicate and adjust plans transparently.** Never defend a feature list by ignoring feedback, risks, or real needs.

A well-coordinated Agile team knows not only **who is doing what today**, but also **why that work matters, what evidence shows it helps, and what would cause the team to change its plan**. When vision, roadmap, release plan, and daily work connect into a learning loop, software can be delivered incrementally and adapt to what the team genuinely discovers along the way.
