# Equating Agile with High Working Speed or Lack of Planning

A team developing an online learning platform was asked to “be more Agile” to ship the **Resume Learning** feature as fast as possible. Management set a target to complete more story points each Sprint than the previous one, required everyone to pick up new work as soon as they were free, cut refinement time to “reduce meetings,” and announced that because Agile embraces change, there was no need to agree on goals or a release schedule. The result: Developers context-switched continuously, many user stories remained unfinished, the progress API had not been checked for authorization, and learners still had to manually search for their current lesson.

Another team did not try to increase typing speed. They clarified the **learner problem**, chose a **small valuable slice**, set a clear **Sprint Goal** or workflow goal, controlled the amount of work in progress, integrated and tested early, gathered feedback, and updated the plan. They might complete fewer tickets, yet they **delivered working, reliable software that met real needs sooner**.

The common mistake of the first approach is **equating Agile with working fast, always staying busy, minimal documentation, no forecasting, and no planning**. Agile does not advise organizations to run people at maximum utilization, skip quality, or stop thinking about the future. Agile is **disciplined adaptability**: having direction, planning appropriately for what is known, creating working software, inspecting reality, and adjusting as new things are learned.

This lesson belongs to the **Common Mistakes** chapter of the **AGILE_DEVELOPMENT** module. Its content connects Agile values and principles with user stories, backlogs, Scrum, Kanban, Extreme Programming (XP), flow metrics, and continuous improvement. All numbers in examples are **hypothetical for learning purposes**, not mandatory adoption standards.

> **Core thesis:** Agile does not mean “the faster the better” or “no planning needed.” Agile aims for the **ability to deliver value reliably, learn from feedback, and change direction at acceptable cost and risk**, through **continuous planning and a sustainable pace**.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **busyness speed**, **work completion speed**, **time-to-value**, and **adaptability**.
2. Explain why the Agile principle “responding to change over following a plan” **does not reject planning**.
3. Identify the types of plans needed: **Product Goal, outcome-oriented roadmap, Product Backlog, Sprint Goal/Sprint Backlog, flow policies, and release plan**.
4. Understand **timeboxes, feedback cadence, refinement, forecasting**, and how to adjust scope when new information emerges.
5. Recognize the consequences of **overload, high WIP, context switching, missing tests, technical debt, and velocity targets**.
6. Use **cycle time, throughput, work item age, WIP, quality, and product outcomes** to evaluate improvement instead of counting busy hours or story points.
7. Explain **the roles of Scrum, Kanban, and XP** in balancing adaptive planning and sustainable quality.
8. Handle situations where **customers change requirements mid-Sprint** without automatically treating every change as an order to implement immediately.
9. Distinguish **probabilistic forecasts from target commitments**, especially under uncertainty, dependencies, or incidents.
10. Propose a small improvement with a hypothesis and guardrails when a team is being pressured to “go faster with less planning.”

## 2. Two Independent Misconceptions That Often Travel Together

| Misconception | Misunderstanding | Typical Resulting Behaviors | What Agile Actually Encourages |
| --- | --- | --- | --- |
| **Agile = high speed** | Everyone must write more code, close tickets fast, and increase velocity continuously | Working overtime, taking on many tasks, skipping tests, evaluating individuals by output | **Delivering value early and frequently**, maintaining quality, learning fast, optimizing the end-to-end flow |
| **Agile = no planning needed** | Because requirements change, there is no need for goals, forecasts, backlogs, or dependency preparation | Changing priorities daily, vague commitments, ad-hoc releases | **Planning at an appropriate level and adapting regularly** based on new information |

The two misconceptions can amplify each other: without priority direction, everything becomes “urgent”; when everyone is always busy, there is no time left for discovery, testing, and updating plans; when quality drops, fixing defects consumes capacity, prompting management to demand “running even faster.”

### Overload Spiral Diagram

~~~mermaid
flowchart TD
    A["Pressure: must go faster"] --> B["Take on many items at once<br/>cut preparation time"]
    B --> C["WIP and context switching rise"]
    C --> D["Stories age, integration and testing happen late"]
    D --> E["Rework, defects, and slow feedback"]
    E --> F["Value reaches users slowly"]
    F --> A
    G["Limit WIP, clear goals,<br/>test early, sustainable pace"] -. "Break the spiral" .-> C
~~~

**The spiral is only a model for investigating problems**; not every slow team suffers from high WIP. The cause might be vague requirements, missing environments, contract changes, legal dependencies, or skills that need to be learned. Observe the data before choosing a solution.

## 3. What Does the Agile Manifesto Say About Planning and Speed?

One of the four values of the Agile Manifesto is **“Responding to change over following a plan”**—prioritizing **responding to change** over **rigidly sticking to a plan**. The Manifesto’s preamble also emphasizes: while there is value in the items on the right, the items on the left are valued more.

This has three implications:

1. **Having a plan is necessary.** Without a plan or goal, an organization cannot tell what is changing, why it is changing, or what the opportunity cost is.
2. **Do not turn plans into immutable truth.** When real feedback shows users need something else, the team must have the authority to inspect and adapt.
3. **Conditional change, not chaos.** A change must be weighed alongside the Product Goal, quality, risk, capacity, dependencies, and real commitments.

The Agile principles also emphasize **delivering working software frequently**, **maintaining a sustainable pace**, **continuous attention to technical excellence and good design**, **simplicity**, and **regularly reflecting to adjust**. No principle requires “every Sprint must have more points” or “workers must be 100% busy.”

### “Delivering Software Frequently” Does Not Mean “Rushing”

Delivering frequently helps **reduce change size, shorten feedback loops, and shrink the risk radius per delivery**. To achieve it, teams usually need more discipline: story slicing, risk-based automated testing, early integration, release management, and a clear Definition of Done. Cutting necessary steps may make a demo appear sooner, while **verified value arrives later**.

## 4. Distinguishing “Fast” Through Four Questions

When leadership or customers ask to “go faster,” the team should ask **fast at which step and for what outcome**.

| Dimension | Right Question | Possible Data | What It Does Not Prove |
| --- | --- | --- | --- |
| **Activity speed** | How fast does an individual perform operations/write code? | Operation time, commit count if appropriate for technical investigation | Value, quality, whole-team performance |
| **Flow speed** | How long does a work item take from start to finish? | Cycle time, work item age, blocked time | Whether the feature solves the right need |
| **Delivery speed** | How fast does a verified change reach the usage environment safely? | Technical change lead time, CI feedback, deployment duration | Whether the feature is enabled for users or benefits them |
| **Value feedback speed** | How long does it take from hypothesis to user evidence? | Time-to-feedback, task success, user feedback, cohort metrics | Long-term impact being conclusively proven |

### Contrasting Example

Team A finished the frontend for Resume Learning in **two days**, but had to wait **12 more days** for the API, security review, and staging. Team B spent **three days** creating the first integrated slice that passed authorization checks and could be tried by learners. You cannot conclude A was “faster” simply because the code they owned was written earlier; you must examine **work boundaries and end-to-end outcomes**.

### Time Is Not Everything

A quick fix that exposes checkpoints is **unacceptable**, even if lead time decreases. A feature released early that still fails to help learners find their lesson lacks **product outcome**. Adaptability requires **time, quality, learning capability, and value** together.

## 5. Agile Still Has Multiple Levels of Planning

An Agile organization typically maintains **plans across different time horizons and levels of detail**. The further out a plan reaches, the more flexible it must be under uncertainty, while work currently in execution must be clear enough to verify quality.

| Planning Level | Question | Learning Product Example | How It Adapts |
| --- | --- | --- | --- |
| **Product direction / Product Goal** | What is the desired future state of value? | Learners return to the right learning journey reliably | Adjusted when strategic evidence changes |
| **Outcome-oriented roadmap** | Which problems/opportunities are worth exploring first? | Finding lessons, saving progress, multi-device support | Updated when hypotheses, costs, or dependencies change |
| **Product Backlog** | What ordered work improves the product? | Resume Learning stories, authorization tests, task observation | Continuous refinement and ordering |
| **Sprint Goal / Sprint plan (if using Scrum)** | What is the current shared objective and how will it be achieved? | Eligible learners open the right unfinished lesson from the course page | Developers adapt Sprint Backlog as they learn; protect the Sprint Goal |
| **Workflow/flow policy (if using Kanban)** | When to pull, prioritize blockers, handle WIP? | Do not pull a new story if Review is full | Inspect and adjust policies using data |
| **Release/rollout plan** | When can a safe version reach users and be monitored? | Pilot release of Resume Learning, monitor checkpoints | Adjust exposure, halt if guardrails are breached |

A team does not need to use **every technique and template** in the table. What matters is having **direction, decision authority, concrete short-term plans, and an update mechanism**.

### A Plan Does Not Have to Be a Fixed Schedule for Every Feature

A roadmap can describe **problems to solve, confidence levels, and expected timeframes**, without locking exact dates for every feature before solutions are explored. If real contractual or regulatory deadlines exist, the team must still **plan dependencies and manage risks on time**; Agile does not erase real obligations.

## 6. Adaptive Planning Is a Loop, Not a Single Meeting

~~~mermaid
flowchart LR
    A["Goals and user<br/>problems"] --> B["Forecast and select<br/>priority slice"]
    B --> C["Short-term plan<br/>with clear quality"]
    C --> D["Build, integrate,<br/>verify early"]
    D --> E["Inspect Increment<br/>and feedback"]
    E --> F{"Assumptions still hold?"}
    F -->|Yes| G["Continue / expand<br/>safely"]
    F -->|No or unclear| H["Revise hypothesis,<br/>update backlog/plan"]
    G --> E
    H --> A
~~~

Agile planning can happen when the **Product Backlog is refined**, during Sprint Planning, each time Developers adjust their plan in the Daily Scrum, during the Sprint Review when the product is inspected, or when a Kanban team pulls work according to policy. It is not “plan once and let the team run on autopilot.”

### How Much Planning Is Enough?

There is no fixed percentage of planning time suitable for every team. Preparation must match:

- **Product uncertainty:** if needs are unclear, early discovery/experimentation is needed.
- **Technical risk:** data migrations, authorization, and production environments require deeper verification.
- **Cross-team dependencies:** contracts and communication points are needed early enough.
- **External deadlines:** academic terms, contracts, or laws may require clear forecasts.
- **Feedback speed:** if a small solution can be tested in a few days, there is no need to design every detail for six months ahead.

The goal is not to **minimize meeting time at all costs**, but to make **planning cost proportional to value and risk**, enabling participants to make good decisions and adapt when needed.

## 7. Why Skipping Planning Often Slows Teams Down

Without priority direction, a team may take work from **the most recent or loudest requester**, leaving half-finished work behind. Without clarifying acceptance criteria, the team codes the wrong business rules. When skipping integration planning, producers and consumers discover incompatible APIs at the end of the cycle. Each time, this **creates rework and extra waiting**.

| Omitted Planning | Likely Consequences | Minimum Useful Plan |
| --- | --- | --- |
| **Product Goal / priorities** | Every request is “urgent,” unable to say no to low-value work | Align on problems, trade-offs, and who orders the Product Backlog |
| **User stories / acceptance examples** | Functionality matches developer assumptions but fails business rules | Clarify a few key examples before coding |
| **Dependency planning** | UI finishes while API/schema is not ready | Identify owners, contracts, and integration conditions early |
| **Quality planning** | Data and authorization bugs appear only after release | State risks, test strategy, Definition of Done |
| **Release/rollback considerations** | Code exists but cannot reach users safely | Plan exposure, monitoring, and recovery when needed |
| **Feedback plan** | Released without knowing if it helped anyone | Define outcomes, data sources, and evaluation timing |

**No planning** can create the illusion of starting early, while **time until software is useful and safe** actually grows longer.

## 8. “Responding to Change” Does Not Mean Accepting Every Request Immediately

New feedback can be important. Yet if every idea or email is immediately pulled into Doing, the entire system is disrupted, the Sprint Goal loses meaning, and completion times become unpredictable.

### Classify Changes Before Deciding

| Change Type | Example | Appropriate Response |
| --- | --- | --- |
| **Severe incident** | Exposed learning access or lost checkpoints in production | Handle immediately via incident/severity policy, protect data |
| **New information invalidating current goal** | Users do not need a broad dashboard; they need clear Resume Learning | Product Owner/team review priorities, goal, and options |
| **Scope clarification within same goal** | Pick most recent unfinished lesson or user-chosen lesson? | Clarify examples; Developers adapt implementation plan |
| **New non-urgent idea** | Add a new badge while building progress flow | Place in Product Backlog, evaluate value and ordering |
| **Emergent technical change** | Incompatible API contract | Coordinate resolution and adjust forecast, preserve quality |
| **Real deadline** | New accessibility regulation takes effect on a known date | Plan backward from mandatory constraints, manage risk |

### Questions Before Taking On New Work

1. What **user problem does it solve**, and what evidence supports it?
2. Is it an **incident or mandatory obligation**?
3. Does it support the **Product Goal/Sprint Goal**, or change them?
4. If started immediately, **what work will be delayed or stopped**, and who accepts the trade-off?
5. Is there capacity and a way to protect the **Definition of Done/guardrails**?
6. Can we **test a smaller slice** to learn before making a large investment?

**Agility is not the absence of boundaries.** Agility is valuable when an organization knows **what must hold firm** (goals, quality, obligations) and **what can adapt** (solution scope, ordering, work plans).

## 9. Scrum: Goals, Plans, and Daily Adaptation

Scrum is a lightweight framework for generating value through adaptive solutions for complex problems. **Scrum does not mean “do whatever you want in a Sprint” or “increase story points every Sprint.”**

### Related Artifacts and Commitments

| Artifact | Commitment | Role in Planning |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Defines the future state of the product; backlog is ordered and refined as learning occurs |
| **Sprint Backlog** | **Sprint Goal** | Expresses the Sprint objective, selected Product Backlog Items, and actionable plan, updated as work progresses |
| **Increment** | **Definition of Done** | Ensures work counted as an Increment meets defined quality standards |

These three commitments are not “speed-boosting KPIs.” They provide **direction, transparency, and quality** so the Scrum Team can inspect and adapt without losing sight of shared objectives.

### Sprint Planning Is Not Just Splitting Tickets

Sprint Planning addresses essential topics:

1. **Why is this Sprint valuable?** The Product Owner proposes how the product could increase value, and the Scrum Team collaborates on a Sprint Goal.
2. **What can be Done this Sprint?** Developers select appropriate Product Backlog Items based on past experience and current capacity, in discussion with the Product Owner.
3. **How will the chosen work get done?** Developers plan the work needed to turn selected PBIs into an Increment meeting the Definition of Done.

This is a **practical, adaptable plan**, not a contract forcing each person to finish a fixed number of points regardless of new discoveries.

### Daily Scrum Is Not a Work-Hours Report

The Daily Scrum helps Developers **inspect progress toward the Sprint Goal and adapt the Sprint Backlog**. If two stories are waiting for review, they can adjust collaboration, pair, or prioritize finishing—rather than each person reading a task list to a manager.

### Sprint Review Is Not a Ticket-Count Demo

The Sprint Review is for inspecting **Sprint outcomes, product status, and environment**, collaborating with stakeholders, and deciding next adjustments to the Product Backlog. A product can be verified and released **before the Sprint Review** if the Increment meets quality and release policies; teams do not need to wait until Sprint end for feedback.

### Sprint Retrospective Is Not “Try to Work Faster”

The Scrum Team inspects what helped or hindered **quality and effectiveness**, then selects practical improvements—for example, changing review agreements or increasing test automation when integration is blocked. Improvements should be evaluated by **flow, quality, value, and sustainability**, not individual speed alone.

## 10. When Requirements Change Mid-Sprint: Protect the Sprint Goal, Not Every Fixed Task

A common misunderstanding is “Agile welcomes change, so the customer can add a story anytime and the team must do it immediately.” In Scrum, the Sprint Goal provides **coherence and flexibility**; the scope of work needed can be clarified or renegotiated as more is learned, **provided it does not endanger the Sprint Goal or reduce quality**.

### Practice Scenario

The Sprint Goal is **“Eligible learners can reopen the right unfinished lesson.”** Mid-Sprint, the team discovers:

- **Issue A:** If a learner uses two devices, checkpoints may conflict, affecting the goal and data correctness.
- **Request B:** Marketing wants a learner leaderboard for next month’s campaign.
- **Incident C:** An API returns another account’s checkpoint in an error case.

| New Item | Reasonable Response | Why |
| --- | --- | --- |
| **A — conflicting data** | Developers and Product Owner clarify rules; adjust Sprint Backlog and scope to preserve Sprint Goal/DoD | Direct learning about how to achieve the goal safely |
| **B — leaderboard** | Product Owner adds to/orders Product Backlog; consider a future Sprint or an explicit trade-off | Does not automatically interrupt the current objective |
| **C — data exposure** | Handle urgently per incident/security policy; reassess plan, capacity, and impact | User safety is a non-negotiable guardrail |

### Who Decides What in Scrum?

The Product Owner is accountable for **maximizing value and effective Product Backlog management**. Developers are accountable for **creating an Increment meeting the Definition of Done** and adapting the execution plan. The Scrum Master supports the Scrum Team and organization in **practicing Scrum effectively**. The team can renegotiate scope with the Product Owner during the Sprint when needed.

If the Sprint Goal becomes **obsolete**, **the Product Owner has the authority to cancel the Sprint** per the Scrum Guide. That is different from any manager or stakeholder arbitrarily changing the Sprint Goal daily. “Canceling the Sprint” should not be used as a routine management trick to force extra work in.

### A Reasonable Conversation

> **Stakeholder:** “Can we add the leaderboard into this Sprint? We’re Agile.”  
> **Product Owner:** “That could be a good idea. This Sprint is focused on learners reopening lessons safely. I’ll review the leaderboard’s value and urgency, and make explicit what would have to give if priorities shift. Unless this is an urgent incident or obligation, we’ll put it in the Product Backlog to order. The team will protect the Sprint Goal and quality.”

That is **responsible adaptation**, not rigidity or resistance to customers.

## 11. Velocity Does Not Measure Value and Is Not an Individual Productivity Metric

**Velocity** is typically the number of story points (or equivalent estimation units) of work items completed as defined by a team in a Sprint. It is an **optional internal planning/forecasting tool**, not a mandatory Scrum Guide metric, nor a productivity unit comparable across teams.

### Four Misconceptions to Avoid

| Misconception | Why It Is Wrong | Better Use |
| --- | --- | --- |
| “Team A’s velocity 60 is better than Team B’s 30” | Estimation scales, work types, and Definitions of Done differ | Compare the same team’s history to inform forecasts when appropriate |
| “Velocity must increase 10% every Sprint” | Capacity is finite; work and uncertainty vary | Track predictability, flow, quality, and outcomes |
| “Whoever finishes more story points performs better” | Points estimate **work items**, not individual contribution; incentivizes gaming points | Evaluate collaboration quality and value in context, not point rankings |
| “Completing points means meeting the Sprint Goal” | PBIs can be Done without achieving a shared goal, or the Sprint Goal can be met with adjusted scope | Inspect the Sprint Goal, Increment/DoD, and product outcomes |

### Why Velocity Growth Targets Lead to Inflated Numbers

Suppose a team finishes **10 stories × 3 points = 30 points** in a Sprint. When management demands 45 points, the team might:

- Re-estimate the same type of work from 3 to 5 points.
- Split one story into multiple tasks with a higher point sum.
- Pick only easy work, deferring hard bugs or technical debt.
- Call work Done when code is merged without integration or testing.
- Work overtime for short-term cosmetic numbers.

In every case, **velocity can rise while value-delivery capability does not**, and quality and trust may even drop. Turning a metric into a reward/punishment target usually **destroys its original forecasting usefulness**.

### When Is Velocity Still Useful?

Within a stable team with a fairly consistent estimation scale and Definition of Done, historical Done points can help set **expectations about a capacity-appropriate workload**. It is just **one input** alongside uncertainty, dependencies, time off, and work nature. It must not be treated as a commitment that the next Sprint must equal or exceed the previous one.

## 12. “Always Busy” Differs from “Finishing Value”: The Harm of High WIP

**Work in Progress (WIP)** is work that has started but not yet reached the workflow finish point. If everyone must always have multiple assigned items, the system may optimize **individual utilization** while lengthening the time each item takes to reach Done.

### Illustrative Example of Two Ways of Working

| Approach | Signs | Risks or Outcomes to Watch |
| --- | --- | --- |
| **A — pull new work whenever free** | 12 stories Doing, Review/Verify full, 3 unresolved blockers | Much unfinished work, context switching, waiting reviews, aging stories |
| **B — prioritize finishing** | 4–6 stories active, Developers assist with review/testing as needed | Less parallel work, earlier feedback; still need to check throughput and quality |

You cannot conclude B is better in every case from low WIP alone. **Overly tight WIP limits or mismatched skills can also create waiting**. The solution is to choose workflow policies, experiment, and measure.

### Visualizing the Flow of Work

~~~text
Approach A — start many, finish few

Ready      Doing               Review/Test        Done
  ▢       ▣ ▣ ▣ ▣ ▣ ▣           ▣ ▣ ▣ ▣             ✓
          ▣ ▣ ▣

Approach B — start just enough, help finish

Ready      Doing               Review/Test        Done
  ▢ ▢ ▢    ▣ ▣                   ▣ ▣                 ✓ ✓ ✓
~~~

The diagram only illustrates structure, not real data. What matters is **seeing the entire flow of started work** and actively resolving blocked items; do not hide blockers by moving them to a list outside the workflow.

### Little’s Law: A Flow Relationship, Not an Individual Productivity Formula

For a sufficiently stable system with consistent units and clear flow boundaries:

\[
\text{Average WIP}\approx\text{Average Throughput Rate}\times\text{Average Cycle Time}.
\]

For example, if a system has an average throughput of **2 items/day** and an average WIP of **10 items**, the corresponding average time in the system is around **5 days**, assuming the conditions of the relationship hold. This is an **average descriptive relationship**; halving WIP does not guarantee every story finishes twice as fast. Instability, changing work-item units, WIP outside boundaries, and fluctuating demand can cause misinterpretation.

### Finishing-First Policy

An agreement worth trying is: “When Review/Verify reaches its WIP limit, Developers look at items nearest Done or blocked to help before pulling a new feature.” The team tracks **work item age, cycle time, throughput, escaped defects, and overtime** to learn whether the change helps.

## 13. Sustainable Pace Is Not a Reward After a Deadline

The Agile Manifesto states that **Agile processes promote sustainable development**, maintaining a constant pace indefinitely. This is not advice to “only work when comfortable”; it is a practical observation: **chronic overtime, loss of focus, and neglected technical maintenance usually cause bugs and rework to accumulate**, making the system less adaptive.

### When to Question a Demand to “Go Faster”?

- The team repeatedly overcommits beyond capacity and compensates on weekends.
- Every Sprint adds urgent work without updating goals or forecasts.
- Workers are afraid to give higher estimates or report blockers for fear of judgment.
- Quality checks are deferred with promises to “fix after release.”
- Specialist reviewers/SREs receive requests from many teams, perpetually on-call without recovery time.
- Done ticket counts rise while **production bugs, attrition, data incidents, or support load** climb alongside them.

### Realistic Capacity Planning

A two-week Sprint with **10 nominal working days** does not mean a Developer has **10 uninterrupted coding days**. Business discussions, reviews, testing, production support, leave, and skill learning must be accounted for. There is no universal “plan only 70% capacity” rule; rely on **comparable history and real needs**.

### People Guardrails

Improvements should monitor **unwanted overtime, context switching, cross-support levels, safety to raise impediments, and post-incident recovery**. Data collection must respect privacy; do not use individual minute-tracking sheets to judge who is “less Agile.”

### When Real Incidents Require Urgency

A severe data-loss incident may require emergency mobilization. **Sustainable pace does not mean ignoring incidents.** It requires the organization to maintain **severity policies, reasonable on-call rotations, reserve capacity, recovery, and post-incident learning**, then adjust normal plans rather than treating emergency disruptions as free productivity.

## 14. Kanban: Planning and Limits Through Flow Policies

Kanban does not require Sprints or planning a fixed list every two weeks. However, it **does not mean skipping priorities, capacity, completion criteria, or forecasting**. Kanban relies on a **Definition of Workflow (DoW)** to clarify work boundaries, states, policies, and WIP control.

### Elements That Must Be Clear

| Element | Question | Example |
| --- | --- | --- |
| **Work item types** | Which work items share the workflow? | Small features, routine bugs; incidents may have a separate lane |
| **Start/finish** | When does an item start and count as finished? | Starts at Doing; Done when meeting applicable criteria |
| **WIP control** | How many can be active at once, and what happens when full? | When Review hits limit, prioritize helping finish |
| **Explicit policies** | How are pull, blocked, expedited, and quality handled? | Unclear work items are not pulled; incidents follow policy |
| **Flow metrics** | What do WIP, throughput, work item age, and cycle time show? | Watch item age, variability, and trends |
| **Service Level Expectation (SLE)** | At what probability is an item expected to finish within how long? | E.g., 85% of small features within 10 working days |

### SLE Is Not an “Absolute Deadline”

An SLE such as **85% in 10 days** carries probabilistic meaning within a defined scope; it does not guarantee 100% of items finish by day ten. An item currently at 9 days should trigger inspection of **blocked reasons and risks**, not automatic blame on the assignee for “being late.”

### Do Not Force Kanban Into “Not Knowing What’s Next”

A Kanban team still needs **replenishment/prioritization** to select work aligned with goals and capacity, know what has been committed under policy, and forecast from data. The difference lies in **how flow and pull cadence are managed**, not an absence of planning.

## 15. XP: Speed of Change Comes from Quality and Technical Feedback

Extreme Programming (XP) directly addresses the misconception “cut tests to go fast.” XP encourages practices such as **TDD/test-first, continuous integration, refactoring, pair programming, simple design, and small releases**, keeping changes small and surfacing feedback sooner.

| Rushed Approach | Consequence | XP Practice That Can Help |
| --- | --- | --- |
| Building large features before integrating | Contract/API breaks appear late | CI and frequent integration |
| Skipping checkpoint rule checks | Data bugs surface after release | Risk-based TDD/unit/API tests |
| Skipping refactoring because it “doesn’t build features” | Code becomes hard to change, later work slows down | Test-protected refactoring |
| One person understands every hard part | Reviews and bug fixes wait on a specialist | Pairing/knowledge sharing |
| Releasing only when everything big finishes | Slow user feedback | Small releases / valuable vertical slices |
| UI shows success before API confirms | Users trust a false save state | Business examples, tests, and clear states |

### Example of Testing a Quality Condition

~~~gherkin
Feature: Resume Learning authorization and progress state

  Scenario: Learner reopens the right unfinished lesson
    Given learner A has active access to course K
      And A's checkpoint is at lesson B
    When A selects Resume Learning
    Then the system opens lesson B
      And does not expose another user's progress

  Scenario: Show saved status only after confirmation
    Given learner A is studying lesson B
    When the checkpoint save request is rejected by the system
    Then the UI does not display Saved successfully
      And the user receives an appropriate failure notice
~~~

Illustrative scenarios must be **confirmed against real business rules**. Automated tests alone do not prove every safety requirement; exploratory testing, architecture review, and risk assessment are still needed where appropriate.

### Technical Excellence Is a Prerequisite for Agility

When code lacks regression tests and environments are unreliable, every small change risks major fallout, forcing the organization into rigid plans to avoid risk. Technical investment aims to **lower the cost of controlled change**, not serve as “side work” done only when the backlog is empty.

## 16. User Stories and Backlogs: Prioritize Value, Not Item Count

Another misconception is “going fast” by **splitting every user story into as many tasks as possible**. Breaking down work can support planning, but if completed pieces **do not create a usable journey**, output metrics become misleading.

### Example of Splitting Resume Learning

**Splitting by technical layer:**

1. Build the UI button.
2. Build the checkpoint retrieval API.
3. Build the database table.
4. Write integration tests last.

Each part can close a separate ticket, yet **no learner-usable slice exists** until all parts integrate properly.

**Splitting by value and risk:**

1. Eligible learner with one valid checkpoint can reopen the right unfinished lesson.
2. Learner without a checkpoint receives valid course-start behavior.
3. On checkpoint error/revoked access, do not open the wrong lesson or expose data.
4. Multiple devices or checkpoints: resolve conflicts per confirmed rules.
5. Refine UI after observing what users need.

These slices can be **verified and reviewed incrementally** under quality criteria. They do not have to be released to all users immediately upon reaching Done if risks require controlled rollout.

### Refinement Is Not Waste

Product Backlog refinement is the **ongoing activity of breaking down, adding details, and clarifying** items as needed; it does not have to be one long fixed weekly meeting. A brief, timely conversation about **user stories, acceptance examples, dependencies, and risks** can save days of rework.

### Prioritization Involves Trade-offs

When a stakeholder wants a new feature, the Product Owner can ask about **value, evidence, opportunity cost, and urgency**, then adjust the Product Backlog order. “Agile” does not mean every idea gets built immediately; **saying no or not yet** is sometimes required to deliver better value.

## 17. Forecasts Are Neither Certain Promises Nor “No Need to Forecast”

When software retains uncertainty, knowing the exact completion date is hard. Yet customers, operations teams, and the organization still need **forecasts to coordinate**. Agile encourages clarifying **what is known, what is assumed, probabilities, and options when outcomes shift**, rather than abandoning forecasting.

### Three Concepts to Separate

| Concept | Meaning | Example |
| --- | --- | --- |
| **Target** | Desired outcome or milestone | Want a verified Resume Learning release within the month |
| **Forecast** | Prediction grounded in evidence and assumptions | Likely to deliver 6–9 similar PBIs in two Sprints, assuming dependencies hold |
| **Commitment** | What is committed by role or contract | Sprint Goal and Definition of Done in Scrum; external commitments if any must be managed explicitly |

**A forecast should not automatically be turned into an absolute personal obligation.** Yet “it’s just a forecast” does not excuse failing to explain changing risks, update predictions, or coordinate with affected parties.

### Throughput-Based Forecasting Example

Suppose a workflow has historical throughput over **six weeks of similar work items**:

~~~text
Week:        1  2  3  4  5  6
Items Done:  3  5  4  4  6  2
~~~

That totals 24 items in six weeks, averaging **4 items/week**. If 12 items remain in the backlog **similar in boundaries and nature**, a rough division is:

\[
\frac{12\ \text{items}}{4\ \text{items/week}}=3\ \text{weeks}.
\]

**Three weeks is not a guarantee.** History varies from 2–6 items/week; new demand, leave, incidents, blockers, or item-size changes can shift the forecast. For high-stakes decisions, appropriate **historical data and Monte Carlo simulation / percentile forecasts** can communicate ranges/probabilities alongside assumptions, rather than dividing an average and declaring a hard deadline.

### Options When a Real Deadline Exists

If an academic launch requires releasing before an immovable date, the organization can:

1. **Hold quality and mandatory conditions firm.**
2. Order by **value and risk**, isolating a minimal useful slice.
3. Use data to forecast **achievable scope**, instead of promising every feature.
4. Identify dependencies and contingency options.
5. Report early when actuals diverge from assumptions, negotiating scope or dates within appropriate authority.

**Agile does not eliminate deadlines**; it clarifies **what can flex** to meet deadlines without sacrificing quality or hiding risks.

## 18. Use Metrics to Improve the System, Not Push People to “Run Fast”

A good set of metrics answers **whether the organization is delivering value and learning faster while remaining safe**. Flow, technical, and product metrics serve distinct roles.

| Metric Group | Examples | Supports Decisions About | Should Not Be Used To |
| --- | --- | --- | --- |
| **Flow** | WIP, throughput, work item age, cycle time | Adjusting pull, spotting queues and delay risks | Rank individual productivity |
| **Delivery/reliability** | Time from change to production, deployment frequency, change failure rate, recovery | Investing in CI/CD, rollout, and reliability | Conclude a feature is valuable from deploy count |
| **Quality** | Checkpoint bugs, API authorization tests, escaped defects, flaky CI | Selecting tests and controlling risk | Treat test count or coverage as absolute proof of quality |
| **Product outcome** | Task success, time-to-resume, meaningful return, learner feedback | Selecting solutions and adjusting Product Backlog | Infer causality from a single before/after number |
| **Sustainability** | Overtime, interruptions, blocked reasons, cross-support capacity | Adjusting capacity, policies, and coordination | Micromanage individuals or punish bug reporters |

### Three Measurement Pitfalls That Accompany Speed Pressure

**Pitfall 1 — changing the unit:** A team splits 3 stories into 10 tasks; throughput rises, yet usable slices do not.

**Pitfall 2 — shifting the Done boundary:** Previously Done meant after integration checks; now Done means PR merged, so cycle time “drops” while work remains incomplete.

**Pitfall 3 — hiding trouble:** When blocked days become a ranking KPI, workers stop marking items blocked, making reports look greener while work keeps waiting.

To avoid these pitfalls, define **operational definitions, data sources, measurement boundaries, windows, and exception handling**.

### Short Metric Contract Template

~~~text
METRIC: cycle_time_feature_to_done
PURPOSE: time to bring a feature PBI to DoD within the workflow.
POPULATION: feature PBIs of similar type, excluding incidents if on a separate flow.
START: when work on the PBI begins per documented policy.
FINISH: when the applicable Definition of Done is met.
UNIT: working days; disclose if using calendar days.
WINDOW: items completed within a four-week observation window.
AGGREGATION: median, distribution, item count, and outliers.
SEGMENTS: API dependencies, risk type, mobile/backend if relevant.
GUARDRAILS: errors, rework, security incidents, overtime.
OWNER: person/group accountable for definition and data reliability.
~~~

**If a metric is unreliable, fix the measurement before pressuring a team to hit targets.**

## 19. User Outcomes Are the Closest Ultimate Measure of “Faster”

A team can cut deployment time from three days to 10 minutes, yet if learners still cannot find their current lesson, **we have only improved technical delivery**, not confirmed product value.

### Outcome Chain for Resume Learning

| Level | Example | Next Question |
| --- | --- | --- |
| **Output** | Resume button and checkpoint API included in a DoD-compliant Increment | Have users had a chance to use it? |
| **Exposure** | Feature enabled for an eligible learner cohort | Is it visible and understood? |
| **Task outcome** | Users open the right lesson within a meaningful timeframe | Does it actually reduce friction vs. the old way? |
| **Learning outcome** | Users complete useful learning activity after opening the lesson | Does resuming create real value? |
| **Impact** | Learners achieve learning goals and durable knowledge | Is there long-term evidence ruling out confounding factors? |

**Optimizing for button clicks** can raise clicks while learners still open the wrong lesson. **Optimizing for time-in-app** can keep learners longer because of confusing UI. Outcomes must tie to **the job users want to complete**, with data and experience guardrails.

### Task Success Calculation Example

An experiment observes **180 valid tasks** from eligible learners with an unfinished lesson; **126 tasks open the right lesson within 60 seconds**:

\[
\text{Task success rate}=\frac{126}{180}\times100\%=70\%.
\]

**70% of tasks does not automatically mean 70% of learners.** One learner may retry multiple times; users, sessions, and attempts must be distinguished. Nor can you claim the new button caused the entire shift if reminder campaigns, course changes, or tracking changes happened simultaneously.

### When Technical Metrics Look Good but Outcomes Lag

Teams should neither abandon CI because “it doesn’t help users” nor keep building large features because “we deploy super fast.” **Strong delivery capability** lets teams test different product hypotheses at lower cost. **Technical learning** and **user value learning** complement rather than replace each other.

## 20. A Timebox Is a Limit for Focus and Learning, Not an Order to Cut Quality

A timebox is a maximum/defined period meant to create a **rhythm for coordination and feedback**. In Scrum, a Sprint has a fixed length of **one month or less**; several events are also timeboxed. Teams can also timebox research spikes or clarification workshops.

| Timebox | Value When Used Well | Harmful Misconception |
| --- | --- | --- |
| **Sprint** | Short cadence to inspect progress toward Product Goal via Increment/feedback | “By Sprint end every task must close at all costs” |
| **Sprint Planning** | Select a goal and capacity-appropriate plan | “Just a ticket-assignment meeting so everyone has enough points” |
| **Daily Scrum** | Adapt the plan to advance toward the Sprint Goal | “Everyone reads a status report to management” |
| **Timeboxed Spike** | Reduce technical/product uncertainty with clear learning outputs | “After two days production code must be finished” |
| **Short workshop/refinement** | Clarify a risk or business example | “Once the timebox ends, everything is automatically clear” |

### What “Timeboxing a Spike” Really Means

For example, a two-day spike asks: **“Can we save checkpoints safely when two tabs update concurrently without wrong overwrites?”** Expected outputs might be a **prototype, eliminated assumptions, trade-offs, and remaining risks**, not a finished production feature.

If no answer is reached by the end of the timebox, the team **decides based on evidence**: test further, pick a simpler option, or change direction. Do not promise an unproven technical outcome just to “meet the timebox.”

### Quality Is Not Arbitrarily Negotiable Scope

When deadlines approach, **scope, priority, and solution complexity** can be adjusted within appropriate authority. Mandatory checks must not be arbitrarily skipped, leaving an Increment short of the Definition of Done or violating safety obligations.

## 21. Multi-Team Dependencies and Integration Plans: Fast Silos Can Slow the Whole System

A common mistake is measuring frontend, backend, QA, and platform teams separately and demanding **each team speed up**, while value only emerges when parts **integrate**.

### “Resume Learning” Journey Example

~~~mermaid
flowchart LR
    A["User story:<br/>reopen right lesson"] --> B["UI and user behavior"]
    A --> C["Checkpoint API<br/>and authorization"]
    A --> D["Data/contract"]
    B --> E["Early integration + tests"]
    C --> E
    D --> E
    E --> F["Increment meets DoD"]
    F --> G["Safe rollout"]
    G --> H["Learner feedback"]
~~~

If UI finishes in two days while the API contract waits seven days, **adding two frontend Developers** may not shorten time-to-Increment. Improvement must target **the real barrier**: early contract clarification, self-service staging, vertical slicing, risk-appropriate reviews, and watching end-to-end waiting time.

### Minimum Dependency Plan

| Dependency | What Must Be Clear Before Deep Work | Completion Evidence |
| --- | --- | --- |
| **API** | Producer/consumer, schema, permissions, errors, versioning | Contract/API tests and main-behavior integration |
| **Data** | Checkpoint rules, migration/compatibility, ownership | Tests, migration checks, and data monitoring |
| **Platform** | Environments, pipelines, secrets, and support path | Ability to deploy tested artifacts under policy |
| **Users** | Outcome, verification method, eligible audience | Task success/feedback on target cohort |
| **Operations** | Owner, monitoring, rollback/roll-forward when needed | Clear guardrails and incident handling process |

**Agile does not mean writing hundred-page integration plans for every change.** Yet significant dependencies must be spotted and verified **before they become end-of-Sprint surprises**.

## 22. Designing Conversations That Balance Speed, Scope, Risk, and Value

When leadership says “we need faster delivery,” avoid answering “we will increase velocity by 30%.” Also avoid reacting with “Agile means we can’t commit to anything.” Shift the discussion to **choices with transparent trade-offs**.

### Sample Product-Team Conversation

> **Stakeholder:** “We have to ship the entire progress page before orientation week.”  
> **Product Owner:** “The most important learner goal is returning to the right lesson. If the date is fixed, I propose the Resume Learning slice first; the broad analytics dashboard can be validated and added later. The team will provide a forecast based on understood work, explain dependencies, and keep security checks intact. We need a clear decision on what is prioritized and what stays out of the initial wave.”  
> **Developers:** “We can verify the single valid checkpoint case first, provided we have the API contract and authorization tests. We’ll update the plan as we learn more about multi-device sync.”  
> **Stakeholder:** “Okay, give me a risk-review checkpoint and a compliant preview build to inspect.”

### Four Commonly Negotiable Variables

| Variable | How It Can Adjust | What Not to Do |
| --- | --- | --- |
| **Scope** | Smaller slices, essential outcomes first, drop low-value features | Call half a non-working UI a Done feature |
| **Time** | Shift dates when unconstrained; or publish forecast ranges | Promise hard dates before understanding risks |
| **Capacity** | Remove blockers, support skills, invest in CI, reprioritize | Throw people at a bottleneck without resolving dependencies |
| **Risk/Quality** | Reduce scope, use narrow rollouts, verify with tests | Skip mandatory controls or expose data to “go fast” |

**Not every variable can be traded off.** Critical security requirements or contracts may set non-negotiable constraints; in that case, **adjust the remaining variables** and surface consequences early.

## 23. Case Study: Two Sprints, Two Interpretations of “Be More Agile”

The scenario below is a **learning simulation**. Numbers are chosen to illustrate differences between busyness, planning, and evidence; they are not real project data or proven causal conclusions.

### 23.1. The Product Problem

Platform learners often cannot find their unfinished lessons. The product team wants to provide a **Resume Learning** feature so eligible learners reopen the right lesson with fewer steps while preserving checkpoint accuracy and authorization.

**Related Product Goal:** Learners can maintain a convenient and reliable learning journey.

**Value hypothesis:** With a clear Resume Learning path, eligible learners will reopen the right lesson faster. What must be measured is **task success, task time, checkpoint errors, and feedback**, not click counts alone.

### 23.2. Approach A — “Move Fast, Skip Planning”

Management imposes a 25% story-point increase target. The team skips API contract clarification, sets no Sprint Goal, and accepts all requests for the progress page. Developers pick up tasks by specialty, expecting to integrate at Sprint end; tests are left for “if time remains.”

Across two weeks:

- Days 1–3: UI, API, and database all start without shared examples for checkpoints.
- Days 4–6: Stakeholders add study-time stats and badges; every subgroup reports “in progress” without disclosing what gets delayed.
- Days 7–8: Integration reveals the API returns checkpoints violating access rules in one case.
- Day 9: Everyone stays late fixing bugs; several stories are marked “code complete.”
- Day 10: Demo uses mock data; Increment fails quality criteria and cannot safely reach learners.

Doing ticket counts are very high; estimated story points may also look high. Yet **the Sprint Goal is unclear, no safe usable slice exists, and user feedback has still not arrived**.

### 23.3. Approach B — Clear Goals, Right-Sized Planning, Early Feedback

The team spends brief time verifying the problem and aligning on business examples:

- Learners with valid access and a valid checkpoint reopen the right lesson.
- Learners without a checkpoint receive valid course-start guidance.
- Learners without access cannot read checkpoints or unauthorized content.
- “Saved” status appears only when the backend confirms per business rules.

**Sprint Goal:** “Eligible learners can reopen their unfinished lesson from the course page in an integrated, safe slice.”

The Product Owner and Developers select suitable PBIs; Developers plan tests/APIs and dependencies rather than promising the entire broad dashboard.

### 23.4. Illustrative Plan Within a Two-Week Sprint

| Timeframe | Desired Outcome | Checks and Feedback |
| --- | --- | --- |
| **Sprint start** | Sprint Goal, value slice, contracts, and permissions clarified | Acceptance examples, risks, capacity, and DoD |
| **Early days** | Checkpoint API and UI advance together in a small slice | Unit/API/authorization checks, CI, and pairing as needed |
| **Mid-Sprint** | Valid flow runs in a test environment | Demo real behavior, observe defects, adapt Sprint Backlog |
| **Following days** | Handle key failure cases and end-to-end checks | Regression tests, exploratory checks, inspect blocked age |
| **End or earlier if ready** | Increment meets DoD, safe exposure plan | Learner feedback and Sprint Review to update direction |

This is **not a rigid schedule** forcing steps onto exact days. If an authorization issue appears on day 2, handle it by risk immediately; if the Increment meets DoD on day 7, do not hold it until day 10 merely for demo scheduling.

### 23.5. Hypothetical Outcomes of Both Approaches

| Signal | Approach A | Approach B | What to Interpret |
| --- | --- | --- | --- |
| Work items started | 14 work items | 6 work items | Starting more does not mean finishing more |
| Integrated slices meeting DoD | 0 | 2 goal-aligned slices | B has evidence of usable software, subject to real DoD |
| API clarification wait time | 5 days | 1 day | Signal that early clarification reduces waiting |
| Critical auth bug before rollout | Caught late | Caught via early tests | Timing matters; unseen bugs do not imply none exist |
| Late-Sprint overtime | Heavy | Lower as recorded | Compare workload and incidents, not feelings alone |
| Learner feedback | Cannot collect safely | Collected on suitable test slice | B learns about value, though long-term impact is unproven |

**Do not infer from a hypothetical table that Approach B automatically wins in every situation.** What matters is that B **clarified goals, protected quality, verified by slices, and updated plans as information arrived**, instead of inflating active busywork.

### 23.6. A Real Surprise in Approach B

Mid-Sprint, observation reveals the Resume Learning button is **hard to spot on mobile**. The Product Owner’s question is not “how do we close two more UI stories by Friday?” but “which UX hypothesis needs fixing, what creates fast evidence, and what part of the Sprint Goal remains valid?”

Developers can propose a small label/placement tweak if it **does not endanger the Sprint Goal or quality**, or place deeper validation in the Product Backlog. Adapting from feedback is **not breaking the plan**, but **adjusting a goal-driven plan to create better value**.

### 23.7. Lessons from the Case Study

**Approach A** optimizes starting speed and activity volume. **Approach B** optimizes **time to a correct, verifiable, feedback-generating Increment** by keeping plans clear enough and adaptable.

An Agile plan can change many times. Its value lies in **exposing drift early**, not serving as paperwork defended against reality.

## 24. When a Team Is Overloaded: A Two-Week Recovery Frame

Suppose a team currently has many items in Doing, unclear goals, production bugs, and leadership demanding higher velocity. Do not immediately launch a ceremony-heavy “Agile transformation.” Start with a **short, safe improvement experiment**.

### Step 1 — Clarify Immediate Consequences

Identify **safety, data, or quality incidents** needing immediate attention; protect users before looking at speed. Record real active work and dependencies without deleting items to lower reported WIP.

### Step 2 — Agree on One Value Goal

For example: “During this working window, prioritize bringing the reopen-right-lesson flow to DoD so learners can validate it.” The Product Owner clarifies backlog order; Developers discuss capacity and risks.

### Step 3 — Reduce Newly Started Work

Try a **pull policy**: when review/test queues are full, help finish existing work before pulling a new story. Tune WIP limits to capacity and work types rather than copying fixed numbers.

### Step 4 — Bring Technical Feedback Earlier

Pick a few **high-risk business rules** and add suitable checks in CI/API; clarify wrong-permission and checkpoint-conflict cases. Do not set a goal to increase test counts unrelated to risk.

### Step 5 — Organize Work in Slices

Convert disconnected tasks into **usable, end-to-end verifiable slices**. Confirm completion criteria and when feedback can arrive.

### Step 6 — Inspect Evidence Daily

Check **work item age, blocked reasons, CI health, and quality**; respond immediately to incidents. Use a Daily Scrum or short flow review depending on practice, without turning it into management status reporting.

### Step 7 — Evaluate After an Informative Window

Compare against a baseline using identical definitions: **WIP, median/tail cycle time, throughput, defects, overtime, and user value**. Note alternative explanations; one Sprint with few items cannot support firm conclusions.

### Step 8 — Decide, Don’t Just Meet

Keep, adjust, or stop policies based on evidence; update workflows, automated checks, backlogs, or ownership. Never end with “everyone will try to work faster.”

### Experiment Card Template

~~~text
PROBLEM:
  12 stories in progress, 4 stories waiting review >3 days, late integration bugs.

HYPOTHESIS:
  Prioritizing completion and early API testing will cut waiting time,
  helping stories reach DoD sooner without lowering quality.

CHANGE:
  When Review/Verify is full, support review/testing before pulling new work;
  add checkpoint/authorization checks to CI.

SCOPE:
  Progress-related feature PBIs during a two-week trial.

EVIDENCE:
  WIP, work item age, cycle time, review wait,
  CI reliability, defects, feedback, and team load.

GUARDRAILS:
  No increase in permission leaks/data loss, no sustained overtime demands.

DECISION:
  Keep/adjust/stop after review; handle critical risks immediately.
~~~

**An experiment does not turn every metric into causal proof.** It gives the team **concrete agreements, data, and a learning loop** instead of unverifiable slogans.

## 25. Leadership Responsibility: Do Not Demand Agile While Keeping Old Speed Pressure

An organization cannot expect teams to be autonomous and deliver safely if managers still shift priorities arbitrarily, allocate capacity at 100% busyness, and reward closing high ticket counts.

### System-Level Changes to Consider

| Management Mechanism | Side Effect | Responsible Adjustment |
| --- | --- | --- |
| **Fixing time, scope, and resources despite uncertainty** | Teams hide risks, cut quality, or work overtime | Make trade-offs, forecasts, and scope adjustment rights explicit |
| **KPI to raise velocity every Sprint** | Artificial splitting, point inflation, picking easy work | Use value and flow metrics, never rank people |
| **Requiring 100% busyness** | No capacity for reviews, unblocking, or learning | Lower WIP, balance load across value flow |
| **Injecting work through multiple side channels** | Sprint Goal loses focus and WIP climbs | Clear Product Backlog/triage rules and separate incident lane |
| **Cutting tests/refinement as “non-feature work”** | Bugs and rework pile up late | Protect DoD, time-to-feedback, and risk clarity |
| **Manual approval for every minor change** | Long queues and specialist bottlenecks | Risk-based policies, self-service, and suitable automated controls |
| **Penalizing reporters of blockers or missed estimates** | Data loses honesty | Encourage early risk visibility and system learning |

### What Should Leadership Ask For?

Instead of asking “did the team add 15 more story points this week?”, ask:

- **What value reached users**, and what evidence shows it?
- **What is making work wait**, and which dependencies can management help clear?
- **Which planning assumptions changed**, and what trade-off decisions are needed?
- **How are defects and risks** being controlled?
- **Is team capability growing**, or are results bought with overtime?
- **Which improvement experiments** were reviewed and kept, adjusted, or stopped?

That maintains accountability and transparency without **equating control with micromanaging every work minute**.

### Autonomy Within Clear Boundaries

The Product Owner needs space to **order the Product Backlog by value**; Developers need authority to **choose implementation approaches and protect quality**; Scrum Masters/flow facilitators need ability to **surface and remove systemic impediments**. Yet autonomy never means abandoning compliance, contracts, or data safety.

### When Deadlines Come from Contracts

Leadership must make **non-negotiable obligations** explicit, help teams prioritize scope and allocate suitable capacity, set risk-review checkpoints, and prepare options if forecasts fall short. Never force teams to **promise everything at once** and call it an “Agile commitment.”

## 26. Typical Anti-Patterns and Fixes

### 26.1. “Agile means doing everything urgently”

Every request gets labeled urgent, leaving no real order. **Fix:** distinguish incidents/mandatory obligations from routine ideas; Product Owner orders by value and opportunity cost.

### 26.2. “No need to plan because tomorrow changes”

Teams lack goals, Done boundaries, and forecasts. **Fix:** plan proportionally to uncertainty, update frequently in short cycles; keep Product Goal/Sprint Goal or flow policies clear.

### 26.3. “Velocity must rise every Sprint”

Encourages re-estimation and overtime. **Fix:** use optional velocity only for internal same-team forecasting, watch flow/quality/outcomes, and never compare points across teams.

### 26.4. “Everyone having at least three Doing tickets is productive”

High WIP, context switching, and review queues. **Fix:** prioritize finishing, manage WIP, and inspect work item age.

### 26.5. “Cut tests to hit milestones faster”

Coding time may drop while bugs and fix costs climb. **Fix:** uphold DoD, risk-based testing, CI, and safe releases; adjust scope when needed.

### 26.6. “Definition of Done means PR merged”

May fit an internal technical step, not a real Increment. **Fix:** confirm DoD at product and organizational standards, separating merged, deployed, released, and Done.

### 26.7. “If it demos, it’s Done”

Mock demos hide unintegrated parts, missing security, or missing real data. **Fix:** verify Increments against standards and gather contextual product feedback.

### 26.8. “Every customer change must enter the Sprint immediately”

Sprint Goal scatters. **Fix:** triage urgency, negotiate scope within goal limits, route routine ideas to the Product Backlog.

### 26.9. “Change nothing until the Sprint ends”

Valuable feedback or safety risks get ignored. **Fix:** inspect and adapt continuously; keep the goal while adjusting implementation as learning occurs.

### 26.10. “Sprint Planning is just task assignment”

Nobody knows why the Sprint matters. **Fix:** answer Why/What/How and craft a shared Sprint Goal.

### 26.11. “Daily Scrum is a management roll call”

The team fails to adapt its plan. **Fix:** Developers inspect progress toward the Sprint Goal, clarify blockers, and coordinate actions.

### 26.12. “Sprint Review announces how many points finished”

No product feedback or backlog adaptation occurs. **Fix:** inspect the Increment, environment, and value assumptions with stakeholders.

### 26.13. “Retrospective promises 20% more speed”

No hypothesis or systemic change. **Fix:** pick one concrete lever with a timebox, metrics, and guardrails.

### 26.14. “More deploys mean more value”

Deploys do not guarantee feature exposure or user benefit. **Fix:** inspect time-to-feedback, product outcomes, and reliability.

### 26.15. “Highest throughput team is the best team”

Tiny tickets inflate counts without delivering useful slices. **Fix:** define item types, read flow in context, and cross-check quality/value.

### 26.16. “SLE 85% in 10 days means every item finishes on day ten”

Misunderstands probability and penalizes hard work. **Fix:** use SLE as an expectation and age-management signal, not an absolute promise.

### 26.17. “Skip refinement to save time”

Wrong rules surface when coding is nearly done. **Fix:** clarify stories, examples, and dependencies just enough before starting.

### 26.18. “Starting more work clears the backlog faster”

Queues grow and older items stall. **Fix:** use pull policies, WIP control, swarming, and end-to-end flow inspection.

### 26.19. “When late, just add people”

The bottleneck may be an API contract or review permission; extra people add coordination cost. **Fix:** find real blockers and expand capacity or self-service at the right point.

### 26.20. “Agile allows dropping all documentation”

Essential context on contracts, migrations, operations, and decisions gets lost. **Fix:** maintain **just-enough usable, updated documentation**—neither ceremonial bloat nor total absence.

### 26.21. “Speed matters more than team sustainability”

Success relies on overtime, burning out key people and accumulating bugs. **Fix:** realistic capacity, WIP control, automation, learning, and sound incident policies.

### 26.22. “Every team must run the same framework and velocity”

Ignores support, product, risk, and capacity differences. **Fix:** pick Scrum/Kanban/XP to fit value flow, align on quality standards, and never enforce identical numbers.

### 26.23. “Changing a plan proves poor planning”

Incentivizes hiding new information. **Fix:** distinguish reasonable learning-based adjustments from lack of preparation; examine hypotheses and feedback speed.

### 26.24. “Green KPIs prove Agile success”

Definitions can shift or metrics can be gamed. **Fix:** standardize metric contracts, inspect source data, segment results, keep guardrails, and observe real product decisions.

## 27. 75–90 Minute Workshop: Shifting from “Faster” to “Better Value Delivery”

This is a **suggested practice exercise**, not a mandatory event in Scrum, Kanban, or XP. The goal is to help a team **define the right problem, build adaptive plans, and design verification**, rather than adding new ceremonies.

### Scenario

The Resume Learning team has 11 work items in Doing, 4 items waiting for review over three business days, flaky CI, and learners continuing to report wrong checkpoints. Leadership demands a **25% velocity increase next Sprint** and **cutting meeting time in half**.

| Step | Duration | Activity | Output |
| --- | ---: | --- | --- |
| **1. Look at value** | 10 min | Write which users face what problem and what value is missing | Problem statement tied to learning journey |
| **2. Separate signals** | 10 min | Classify activity, output, flow, quality, outcome | Stop treating velocity as a value goal |
| **3. Map workflow** | 15 min | Identify start/finish, WIP, review queues, dependencies, DoD | Map of wait points and risks |
| **4. Choose goal** | 10 min | Write a Sprint Goal or flow goal and one product hypothesis | Clear direction, not ticket count |
| **5. Right-size plan** | 15 min | Select one slice, quality checks, dependencies, capacity, pull policy | Short adaptable plan |
| **6. Pick improvement** | 10 min | Try WIP control, contract tests, or early clarification | Experiment with owner/timebox |
| **7. Design metrics** | 10 min | Select cycle time/age, quality, product outcome, guardrails | Metric contract and review window |
| **8. Simulate change** | 5–10 min | Stakeholder adds new request or an incident hits | Triage rules, trade-offs, and decision |

### Discussion Questions for the Practice Group

1. Does raising velocity 25% directly solve **wrong checkpoints**?
2. When can “cutting meetings by 50%” help, and when can it harm?
3. If review waiting is the bottleneck, does the team need **more coders or help finishing active items**?
4. If an authorization change carries high risk, what must be verified?
5. When marketing adds a non-urgent idea mid-Sprint, **who orders it and what conditions allow immediate intake**?
6. If quality checks lengthen building the first feature while cutting later defects, how do you evaluate “speed”?
7. What proves learners **actually received value**, beyond a deployed button?

### Completion Criteria

The workshop succeeds when the team leaves with:

- A **problem confirmed by evidence**, not just “we’re a bit slow.”
- A goal tied to **value or value-delivery capability**.
- A plan with **scope, dependencies, quality, and room to adapt**.
- One change to **WIP, engineering, or coordination** with an explicit mechanism.
- Balanced **flow + quality + product outcome + sustainability** signals.
- A way to handle new changes **without discarding goals and commitments**.
- A review checkpoint stating **keep, adjust, or stop** based on results.

## 28. Self-Check Exercises and Suggested Answers

### Exercise A — Classifying the Two Misconceptions

Given these statements:

1. “Agile means not writing plans because requirements will change.”
2. “Every Sprint must increase story points to prove progress.”
3. “When the API changes, we must update the Sprint Backlog and check impact on the Sprint Goal.”
4. “Everyone must pick up a new ticket immediately after finishing coding.”
5. “We have a Product Goal, ordered backlog, and forecasts updated from feedback.”

Classify each as **speed misconception**, **no-planning misconception**, or **sound practice**, and explain why.

**Hint:** (1) no-planning, (2) and (4) speed misconception, (3) and (5) align with adaptive planning.

### Exercise B — Velocity Up While Value Drops

In Sprint 1 the team finished 10 stories × 3 points = 30 points. In Sprint 2 with similar work they changed the scale to 5 points, finished only 9 stories, and saw higher regressions.

1. What is Sprint 2’s velocity?
2. Can you claim productivity rose 50%?
3. What additional evidence is needed?
4. Why shouldn’t teams be rewarded for higher point totals?

**Hint:** Sprint 2 is \(9\times5=45\) points, a 50% rise in **point numbers**, yet the scale changed, fewer stories finished, and bugs rose; **there is no basis to conclude productivity or value increased 50%**.

### Exercise C — Median Cycle Time and Long-Tail Risk

Cycle time (working days) of six items before a change:

~~~text
Before: 3, 5, 7, 9, 12, 20
After:  3, 4, 6, 8, 11, 18
~~~

1. What are the before and after medians?
2. By how many days and relative percentage did the median drop?
3. Why inspect the last item taking 18 days?
4. Does this data prove the WIP policy caused the change?

**Hint:** Before \((7+9)/2=8\) days; after \((6+8)/2=7\) days. Reduction of 1 day, or \(1/8=12.5\%\) relative. Small sample with a slow tail item; check work item mix, blocked reasons, defects, and concurrent changes.

### Exercise D — Forecasting Without Certainty Dates

A workflow’s recent four-week throughput is **3, 5, 2, 6 items/week**, with 16 similar items remaining.

1. What is the mean throughput?
2. By rough division, how many weeks is the estimate?
3. Why is that number not a guaranteed commitment?
4. If semester start is a hard milestone, which variables must be negotiated?

**Hint:** Total 16 items / 4 weeks = 4 items/week; rough division 16/4 = 4 weeks. History varies and dependencies exist; clarify **scope, risk, capacity, contingencies** without dropping DoD.

### Exercise E — Customer Adds Work Mid-Sprint

The Sprint Goal is “learners safely reopen the right lesson.” Mid-Sprint, three requests arrive:

1. Fix a checkpoint bug causing production progress loss.
2. Add a friend leaderboard for next month’s marketing push.
3. Clarify the rule when a learner has two checkpoints.

How should each be handled, by which roles, and does the Sprint Goal need changing?

**Hint:** (1) handle incident immediately; (2) Product Owner evaluates and orders the Product Backlog rather than interrupting automatically; (3) clarify and adapt the plan alongside the goal. Only if the Sprint Goal becomes obsolete is Sprint cancellation considered per the Scrum Guide, and the **Product Owner** holds that authority.

### Exercise F — Timeboxes and Quality

A two-day spike explored two checkpoint-storage options without proving safety under concurrent multi-device writes. Management demands “by the timebox deadline the feature must count as Done.”

1. What outputs is a timeboxed spike meant to produce?
2. What next actions can be chosen?
3. Why cannot it be called a Done Increment?

**Hint:** A spike yields **evidence/knowledge**, not a promised production feature. Options include testing further, narrowing scope, changing design, or seeking a risk decision; an Increment is Done only when it meets the **Definition of Done**.

### Exercise G — Separating Output and Outcome

Classify:

1. “Deployed 12 times.”
2. “95% of API checks run reliably in CI.”
3. “Eligible learners open the right lesson within 60 seconds more often.”
4. “Team closed 20 PBIs.”
5. “Actual data-loss bugs are detected and recovered earlier.”

**Hint:** (1), (4) output/delivery capability; (2) technical evidence/quality diagnostic; (3) product outcome; (5) reliability outcome. No single metric proves total impact.

### Exercise H — Overload and WIP Limits

A team of 8 Developers has 16 features in Doing. Review holds 7 items, with 3 waiting over four days. Leadership wants each Developer to start one more story so “no one sits idle.”

1. Why could adding work slow delivery?
2. Propose a pull/review agreement to test.
3. Which metrics and guardrails should be watched?
4. Can you conclude a WIP limit of 5 fits every team?

**Hint:** Context switching and queues grow; prioritize review/swarming, track age, cycle time, throughput, defects, and workload perception; tune limits to context rather than assuming a universal number.

### Exercise I — Authority and Product Ownership

The Product Owner wants to prioritize fixing Resume Learning based on feedback, yet a manager sends 10 new tasks demanding immediate action, and Developers cannot alter assigned tasks.

1. Which aspects conflict with Agile and Scrum?
2. Who is accountable for ordering the Product Backlog?
3. Who adapts the Sprint Backlog?
4. Which impediments can the manager remove without micromanaging tasks?

**Hint:** Clarify PO authority, Developer accountability, Sprint Goal, trade-offs, and triage. The manager can protect capacity, clear organizational dependencies, and support transparent, sustainable policies.

### Exercise J — Quality vs. Deadlines

Three days before orientation launch, the Resume Learning API still fails a key authorization check. Someone suggests temporarily disabling the check to make the date.

1. Should the check be skipped?
2. What **scope, exposure, or plan** adjustments can be used?
3. When should it be handled as an incident?
4. How do you report to stakeholders without misrepresenting Done status?

**Hint:** Never skip mandatory guardrails; keep the feature off, narrow scope to a safe slice, defer release if possible, or escalate for a proper risk-governance decision. If production leakage already exists, trigger incident policy immediately.

### Exercise K — Flow Improves While Product Outcomes Do Not

After improving CI and WIP, median cycle time drops from 12 to 8 days. Yet learners still open the wrong lesson on mobile.

1. Which capabilities may have improved?
2. Why can’t you conclude the feature creates value?
3. What qualitative feedback should be collected?
4. How should the Product Backlog adapt?

**Hint:** Engineering and flow show positive signs; inspect mobile task success, usability, checkpoints, and permissions. Keep helpful delivery practices while **changing the product hypothesis/design** based on evidence.

### Exercise L — Rewriting a “Go Faster” Demand

Rewrite this statement:

> “The Agile team must raise velocity by 30%, cut meetings, and stop long-range planning.”

into a **verifiable goal** with these fields:

~~~text
Value recipient:
Real problem:
Outcome to improve:
Baseline / measurement:
Scope / timebox:
Change hypothesis:
Guardrails:
Decision owner:
Review milestone:
~~~

**Hint:** Pick one value stream, e.g., “reduce integration waiting time for progress feature PBIs so learners can validate earlier,” tracking WIP, cycle time, authorization checks, quality, and team load. Without a baseline, state **measurement needed** rather than inventing a 30% target.

## 29. Checklist: Is Agile Being Turned Into “Run Fast / Skip Planning”?

### A. Direction and Planning

- [ ] Participants can explain the current **user problem and value objective**.
- [ ] A Product Goal or equivalent product direction exists, not just a ticket list.
- [ ] The Product Backlog is **ordered and refined** from feedback.
- [ ] If using Scrum, a **clear Sprint Goal** exists and the Sprint Backlog is updated by Developers as they learn.
- [ ] If using Kanban, a **Definition of Workflow, pull policies, WIP control, and completion criteria** exist.
- [ ] Plan detail matches **uncertainty, dependencies, and risk**.
- [ ] Real deadlines/contracts have **forecasts, contingencies, and transparent trade-offs**.
- [ ] New requests pass through triage rather than interrupting active work automatically.
- [ ] Plan changes are explained with **evidence and conditions**, not automatically treated as failure.

### B. Quality and Delivery Capability

- [ ] The **Definition of Done** is understood and never lowered to meet reporting milestones.
- [ ] Authorization, data, and safety risks are verified appropriately.
- [ ] The team builds usable **vertical slices**, not disconnected technical-layer tasks.
- [ ] **Early CI/test/integration feedback** exists proportionally to risk.
- [ ] Releases/rollouts have checks and responses when guardrails are breached.
- [ ] Deploy, release, exposure, and product outcomes are **kept distinct**.
- [ ] Quality and changeability are sustained through refactoring and learning when needed.

### C. Flow and Predictability

- [ ] WIP and blocked items are visible honestly.
- [ ] Workers are not forced to stay **100% busy** or hold multiple Doing tickets.
- [ ] The team agrees to **prioritize finishing** when queues reach limits.
- [ ] Cycle time, throughput, and work item age have **consistent definitions**.
- [ ] Distributions and long-tail items are inspected, not just single averages.
- [ ] Forecasts state **assumptions, uncertainty, ranges, and review dates**.
- [ ] SLEs, if used, are understood as **probabilistic expectations**, not absolute promises.
- [ ] Velocity/story points are never compared across teams as productivity.

### D. Value and Feedback

- [ ] Real users are measured or observed, rather than stopping at released feature counts.
- [ ] Product outcome metrics tie to **real tasks or benefits**, not clicks/engagement alone.
- [ ] Feedback can change the **Product Backlog, design, and plan** when warranted.
- [ ] Reports distinguish activity, output, capability, outcome, and impact.
- [ ] **Source data, denominators, cohorts, and causal limits** are checked before concluding.
- [ ] Disproven hypotheses can be **stopped or revised** instead of forced into rollout.

### E. People and Governance

- [ ] Blockers, bugs, and uncertainty can be raised openly without metric penalties.
- [ ] Velocity, commit/ticket counts, or online hours are never used to rank individuals.
- [ ] Capacity accounts for reviews, testing, support, technical learning, and unplanned work.
- [ ] Sustained overtime is not used to “achieve speed.”
- [ ] Product Owner, Developers, Scrum Master, and leadership understand appropriate rights/accountabilities.
- [ ] Cross-team dependencies have owners and escalation paths rather than being hidden off-board.
- [ ] An **outcome-based improvement cycle** exists, beyond promises to “try going faster.”
- [ ] The organization is willing to **keep, adjust, or drop** policies that fail to deliver desired results.

**If many boxes remain unchecked, do not blame the team as “not Agile enough.”** Pick **one high-impact barrier**, design a safe experiment, and evaluate with data to improve the system.

## 30. Quick Q&A on Both Misconceptions

### Does Agile mean building more features in the same time?

**Not necessarily.** Delivering value sooner often comes from **doing fewer things in the right order**, slicing smaller, and cutting rework/waiting. Total feature or ticket count is not value in itself.

### Does Agile forbid long-term planning?

**No.** You can have a Product Goal, roadmap, release goals, investment plans, and long-term forecasts. Simply **clarify what is certain, what is unknown, and when updates occur**. The more detailed and rigid a long-term plan is under uncertainty, the higher its failure risk.

### Does Scrum require finishing all selected PBIs in a Sprint?

The Scrum Team aims for the **Sprint Goal**; Developers select work and plan to produce an Increment meeting DoD. The Sprint Backlog updates as they learn; scope can be renegotiated with the Product Owner as long as it **does not endanger the Sprint Goal or lower quality**. PBIs are not treated as an absolute point quota.

### What if high-value new work appears mid-Sprint?

Assess urgency, impact on the Sprint Goal, risk, and opportunity cost; **routine ideas** go through the Product Backlog, while **critical incidents** follow the urgent response lane. If the Sprint Goal becomes obsolete, the Product Owner has authority to cancel the Sprint per the Scrum Guide.

### Does Kanban mean just pulling work without forecasting?

**No.** Kanban includes workflow policies, WIP limits, replenishment, and SLEs, enabling data-grounded decisions and forecasts. Not having fixed Sprints does not mean having no plans.

### Does XP slow teams down because of writing tests first?

Early steps may spend extra time on tests, yet the goal is **shorter feedback, fewer regressions, and lower cost of change**. Measure real system outcomes: quality, rework, time-to-feedback, and safe delivery capability. Not every task needs TDD applied identically.

### If a deadline cannot move, must quality be sacrificed?

**No.** Prioritize essential scope, verify mandatory conditions, forecast, and surface risks openly. If safe delivery is impossible, state the limits and escalate for proper decisions rather than redefining Done.

### What if a team hits high velocity while users remain dissatisfied?

That signals **current metrics fail to measure value**. Research user needs, define outcomes, and check whether the backlog targets the right problems. Useful delivery capabilities can remain while product direction shifts.

### Can “faster Agile” be captured in a single number?

**It should not rely on one number.** Inspect **time-to-value, quality, flow, uncertainty, and sustainable pace** together within clear boundaries. The purpose is better decisions and improvement, not a leaderboard.

## 31. Further Reading and Summary

- [Agile Manifesto](https://agilemanifesto.org/): the four values, especially responding to change over following a plan.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html): frequent delivery of working software, sustainable development, technical excellence, simplicity, and reflection/improvement.
- [The Scrum Guide](https://scrumguides.org/): Product Goal, Sprint Goal, Product/Sprint Backlog, Definition of Done, Sprint Planning, Daily Scrum, Sprint Review, and Retrospective.
- [The Kanban Guide](https://kanbanguides.org/): Definition of Workflow, WIP, throughput, work item age, cycle time, and Service Level Expectation.
- Kent Beck and Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004): small releases, CI, TDD, pairing, refactoring, and sustainable development.
- Mary and Tom Poppendieck, *Lean Software Development: An Agile Toolkit* (2003): optimizing the system rather than individual busyness, built-in quality, and eliminating waste.
- Donald G. Reinertsen, *The Principles of Product Development Flow* (2009): queues, batch size, variability, and the economics of product development flow.
- Jez Humble and David Farley, *Continuous Delivery* (2010): safely verifying and deploying small changes.
- [DORA](https://dora.dev/): research on software delivery performance and reliability, distinguishing engineering performance from product outcomes.
- Troy Magennis, *Forecasting and Simulating Software Development Projects* (2011): using historical data, variability, and simulation for forecasting; verify applicability to context.
- Jeff Patton, *User Story Mapping* (2014): slicing along user journeys and prioritizing value.

### Summary

**First:** Agile does not mean **working at maximum intensity**. Story points, ticket counts, commit counts, or busy utilization percentages do not measure product value. A sustainable pace, technical quality, and finishing slices matter far more than starting lots of work.

**Second:** Agile does not mean **lack of planning**. Product Goals, backlogs, Sprint Goals, Definitions of Done, Kanban policies, forecasts, and release plans give teams direction and alignment. Good plans **update as learning happens**, rather than serving as unchangeable dogma.

**Third:** Speed must be understood as **time to correct, usable software that generates feedback and value** within safety boundaries. Flow metrics, quality, and product outcomes must be read **together**, never turning one metric into pressure on people.

**Fourth:** When changes arrive, **triage, clarify impact, negotiate scope, and adapt plans responsibly**, rather than accepting everything or rejecting all feedback. Serious risks require immediate action; routine ideas belong to goal- and backlog-driven ordering.

**Key takeaway:** **Agile is disciplined adaptability, not high-speed chaos.** A strong Agile team does not necessarily do more work all the time; it **knows what matters, finishes safely, learns early, changes direction at the right moment, and keeps improving**.
