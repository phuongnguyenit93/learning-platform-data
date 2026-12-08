# Reflecting Regularly and Adjusting How the Team Works

## 1. Agile Principle 12: Reflecting to Change Behavior

The twelfth principle of Agile emphasizes **regularly reflecting together on how to become more effective, then tuning and adjusting behavior accordingly**. Importance rests equally on both halves:

1. **Reflect:** The team inspects what happened, outcomes achieved, difficulties, root causes, and what was just learned.
2. **Tune and adjust:** The team picks a concrete change, applies it in upcoming work, and checks whether that change actually helped.

Holding review meetings without changing anything leaves the principle half-fulfilled. Conversely, constantly changing processes on gut feel without observing outcomes creates churn and hides which changes actually worked.

This principle aligns with the **AGILE_DEVELOPMENT** module's goal: adaptive software development through early feedback, incremental delivery, and continuous improvement. User stories, product backlogs, Scrum, Kanban, Extreme Programming (XP), and workflow metrics all supply evidence for improvement decisions. Yet **no framework or metric automatically replaces learning together and changing how you work**.

### Why "At Regular Intervals"?

Software development carries substantial unknowns: shifting requirements, technical complexity uncovered only during build, cross-member dependencies, user feedback, and integration issues. Evaluating only after many months lets the same problems repeat across multiple deliveries.

Reflecting on an appropriate rhythm helps:

- **Spot issues early:** a delivery stage chronically lags, many items stall blocked, or requirements repeatedly need clarification.
- **Keep effective practices:** recognize why a small tweak lowered defects or smoothed communication.
- **Adapt to context:** coordination habits suited to a three-person team break down as the team grows or turns distributed.
- **Empower improvement:** the people doing the work surface friction and propose changes.
- **Raise adaptability:** teams avoid waiting for a massive reorganization to fix daily habits.

"Regular intervals" does not mandate daily retrospectives. Teams need a cadence short enough to learn promptly yet long enough to observe a change's impact. In Scrum, the Sprint Retrospective provides a clear rhythm; in Kanban, teams review workflow on a cadence suited to their service and delivery speed.

## 2. What Should We Reflect On?

Improvement should never revolve solely around "Who slowed us down?" Effective teams examine their **work system**: goals, workflow, collaboration, technical practices, quality, and feedback responsiveness.

| Dimension | Questions to Examine | Example Evidence |
| --- | --- | --- |
| **Product value** | Did delivered work help users perform better? | Task completion rates, usage feedback, feature adoption |
| **Requirement clarity** | Were user stories and acceptance criteria clear enough at start? | Waiting business questions, rework from misunderstandings |
| **Product backlog** | Is work ordered and sliced reasonably? | Aging items, oversized stories, constant priority churn |
| **Workflow** | Where does work stall, and is too much in progress? | Work in Progress (WIP), cycle time, work item age, blocked time |
| **Technical quality** | What lets bugs escape or makes integration painful? | Post-release defects, test results, CI failures, tech debt |
| **Collaboration** | Do communication and decisions flow smoothly? | Review wait times, feedback waits, cross-team dependencies |
| **Sustainable pace** | Is the current pace healthy for the people doing it? | Prolonged overtime, interruptions, workload feedback |

For example, when Sprints repeatedly miss goals, the team may discover the real story is not "engineers estimate poorly," but:

- Product Backlog Items are too large and integrate only near Sprint end.
- Acceptance criteria get clarified only after coding starts.
- Too much WIP forces constant context switching.
- Authorized stakeholder feedback arrives late.
- Manual regression testing makes completion timing unpredictable.

Inspecting processes and working conditions reveals **actionable system improvements** rather than blaming individuals by default.

## 3. The Continuous Improvement Loop

A reflection cycle can be framed as **observe → understand → pick a change → try → measure → adjust**.

~~~mermaid
flowchart TD
    A["Observe work and actual outcomes"]
    B["Reflect together on what went well and poorly"]
    C["Diagnose causes and pick priority issue"]
    D["Propose one small testable improvement"]
    E["Apply over a defined time window"]
    F["Check impact and capture lessons"]
    A --> B --> C --> D --> E --> F
    F -->|"Keep, tune, or stop experiment"| A
~~~

### Step 1: Gather Concrete Data and Scenarios

Combine **quantitative data** (review wait times, unfinished work counts, post-release bugs) with **qualitative observations** (a miscommunication incident, teammate experience, user comments).

Never open with conclusions like "the team lacks discipline" without concrete evidence. A sharper observation: "In six late items last cycle, four waited over a day for acceptance-criteria clarification."

### Step 2: Create Space for Everyone to Speak

Every involved member needs room to describe events and share perspectives. Facilitators should separate **facts** from **speculation** and keep louder voices from dominating interpretations.

Reflection works only when people feel safe discussing errors and struggles without fear of shaming or punishment for speaking up. This never erases accountability; it makes diagnosing and fixing causes far more effective.

### Step 3: Find Actionable Root Causes

Move from symptom to underlying mechanism. For example, "testing always piles up at cycle end" may stem from oversized user stories, missing test data, flaky CI, or environment limits. **Never assume the first stated cause is the true one.**

Techniques like "5 Whys" help dig deeper, provided you cross-check evidence and allow **multiple contributing causes**. Overly linear "why" chains can obscure systemic factors.

### Step 4: Pick One Small Enough Change

Instead of concluding "we need better communication," pick an observable action:

> "For the next two weeks, every user story entering active work must include happy-path and failure examples; if key business questions remain open, clarify them before starting dependent work."

Good changes name **scope, champion, trial duration, and verification signals**. If an issue sits outside team control, record who can unblock it and how to escalate.

### Step 5: Try It in Real Work

Put the action item on the shared board or task tracker and revisit it during daily work. Observe effects as the cycle unfolds rather than remembering only at the next retrospective what the team agreed to change.

### Step 6: Evaluate and Decide

At the next reflection session, ask: **"Did we actually run the experiment? What changed? Is the evidence convincing? Were there side effects?"**

Then decide to **continue**, **tune**, or **stop** the experiment. If the change was never tried, you cannot call it ineffective—find out what prevented adoption.

## 4. Practical Example: Improving User Story Completion Flow

An e-learning platform team of developers, testers, and a Product Owner routinely opens many user stories at once, leaving items piled in testing near Sprint end. Several items get marked "code complete" without meeting the Definition of Done.

### Before Reflecting

During a two-week Sprint, the team observes:

- Eight user stories opened simultaneously, yet only four meet Definition of Done by Sprint end.
- Many pull requests sit awaiting review until the final day.
- Testing starts late because features integrate in huge chunks.
- Progress feels murky while everyone carries multiple "in progress" items.

These are **hypothetical example figures**, not universal benchmarks. Teams must check their own context and maintain a consistent definition of "done."

### During the Retrospective

Asking "What pushes work to the end?", the team sketches:

~~~text
Oversized user stories
    ↓
Days of coding before first integrated build
    ↓
Huge, hard-to-review pull requests
    ↓
Testing starts late
    ↓
Bugs surface right before Sprint end
    ↓
Unfinished work piles up, missing expectations
~~~

Checking several recent items, they agree to test **two small changes** next Sprint:

1. Split user stories into testable, integrable vertical slices rather than building disconnected full UI, API, and database layers.
2. Cap opening new work when too many items sit in development or review; swarm to finish near-done items first.

They assign champions per experiment and agree on signals: WIP counts, review wait times, ratio of items meeting Definition of Done, and end-of-Sprint overtime.

### At the Next Retrospective

If unfinished carry-over drops without quality slipping, the team has grounds to keep the changes. If reviews stay slow despite smaller pull requests, investigate schedules, reviewer assignment rules, or technical complexity.

**Lesson:** Improvement is confirmed by changed habits and outcomes—not by how many opinions or action items fill meeting notes.

## 5. Running an Effective Retrospective

A reflection session—commonly called a *retrospective*—is one way to practice Principle 12. It need not be formal, yet needs enough structure to reach concrete action.

### Sample 50-Minute Agenda

| Suggested Duration | Activity | Expected Output |
| --- | --- | --- |
| 5 min | Revisit purpose, discussion norms, and previous improvement actions | Shared focus on learning and adapting |
| 10 min | Silent note-taking on positives, difficulties, and observed data | Diverse perspectives captured before debate |
| 15 min | Group themes, clarify cases, pick priority issue, explore causes | Agreement on top issue worth tackling |
| 10 min | Brainstorm options, pick one or two feasible experiments | Concrete actions with champions and trial duration |
| 10 min | Align on tracking, verification signals, and sharing outcomes | Clarity on when and how effectiveness is judged |

This is an **illustrative timebox**, not a rigid template. Larger teams or thorny topics may need adjustments; sensitive interpersonal issues belong in private channels rather than public boards.

### Ground Rules for Safe, Substantive Discussion

- **Cite facts and impact:** "Three pull requests waited over two days for review" works better than "People aren't supporting teammates."
- **Assume everyone acted reasonably given their information and constraints:** then ask which conditions need fixing.
- **Allow silent reflection first:** independent note-taking avoids anchoring everyone to whoever speaks first.
- **Welcome evidence-based disagreement:** seek shared understanding instead of forced consensus.
- **Respect confidentiality:** sensitive personnel issues or private customer details do not belong on open retro boards.
- **Follow up on commitments:** open the next session by checking prior actions.

The facilitator can be a Scrum Master, a teammate, or another fitting person. Their role is keeping discussion balanced and action-focused—never grading individual performance.

## 6. Reflection Techniques to Choose From

These techniques are **discussion facilitation tools**, not mandatory Agile rules. Pick one matching your issue and team maturity.

| Technique | Brief Execution | When Helpful |
| --- | --- | --- |
| **Start – Stop – Continue** | List habits to begin, halt, and keep | Newer teams wanting quick path to action |
| **4Ls: Liked, Learned, Lacked, Longed for** | Note positives, insights, gaps, and wishes | Highlighting both learning and support needs |
| **Timeline** | Plot key events chronologically, compare perspectives | Cycles with heavy change or complex incidents |
| **5 Whys** | Ask why repeatedly and verify each causal hypothesis | One prominent problem needing deeper diagnosis |
| **Workflow mapping** | Trace intake to delivery, mark waiting stages | Long lead times, stalled work, heavy handoffs |
| **Team health check / survey** | Members rate clarity, focus, collaboration, learning | Tracking team sentiment trends over time |

Example using **Start – Stop – Continue**:

| Start | Stop | Continue |
| --- | --- | --- |
| Adding test examples to user stories before starting | Opening new items when review column is congested | Daily code integration and raising blockers early |

After gathering notes, the team **must prioritize**: not every sticky note becomes an action item. Choose a few changes and follow through thoroughly.

## 7. Writing Verifiable Improvement Actions

Retrospective notes often fail when they stop at "improve communication," "review faster," or "raise quality." Those express wishes, not what the team will actually do differently.

Use this pattern:

> **Observed issue → experiment to try → champion → trial window → evaluation signals → review date.**

Example:

| Element | Content |
| --- | --- |
| Issue | Several user stories stalled awaiting answers on business rules |
| Hypothesis | Clarifying edge cases before starting work will cut implementation waits |
| Experiment | Before pulling a story, developer and business rep review input, expected output, and error examples |
| Champion | One teammate volunteers to prompt alignment chats; involved members participate |
| Timeframe | Run for the next two weeks |
| Signals | Blocked stories due to business questions, clarification wait time, misunderstanding rework |
| Review | Next retrospective: keep, tune, or stop experiment |

Do not force every issue through a heavy template. At minimum, answer: **"Next week, who will do what differently, and how will we know it helped?"**

### Embedding Improvements Into Daily Work

Depending on workflow, place action items on the Kanban board, Sprint Backlog, team action list, or dedicated improvement lane. If an action takes substantial effort, account for its capacity during planning—otherwise feature work pushes improvements to the bottom every cycle.

Sometimes improvements are technical: stabilizing CI pipelines, automating tests on fragile flows, or revising review rules. Sometimes they are organizational: clarifying decision owners or easing cross-team dependencies. **Match the fix to the cause** rather than turning every problem into another meeting.

## 8. Measuring Improvement Without Turning Metrics Into Bad Targets

Metrics test hypotheses yet carry limits. Align on definitions, timeframes, and context before comparing periods.

| Metric or Signal | Interpretation | Usage Caution |
| --- | --- | --- |
| **Cycle time** | Time from active start to completion within defined boundaries | Keep start/end consistent; inspect distributions, not averages alone |
| **Lead time** | Time from agreed intake point to delivery | State exact boundaries since organizations define them differently |
| **Work in Progress (WIP)** | Count of items currently in active states | High WIP correlates with context switching and long completion times |
| **Throughput** | Items finished in a time period | Watch item size; never use to rank individuals |
| **Blocked time** | Time awaiting decisions, access, environments, reviews, or dependencies | Surfaces non-coding bottlenecks |
| **Escaped defects** | Bugs discovered after reaching defined environment or users | Read alongside severity and release volume |
| **User task completion** | Can users accomplish goals on delivered capabilities? | Keep scenarios and measurement consistent |
| **Team feedback** | Clarity of goals, workload, supportiveness | Never treat a single sentiment poll as conclusive |

Suppose after limiting WIP, cycle time drops. That is encouraging—yet check what else shifted at the same time: smaller items, fewer outages, staffing shifts, or relaxed "Done" criteria. **Correlation does not prove causation**; small experiments with before/after tracking and recorded context support sounder learning.

System-improvement metrics must never become tools for individual pressure. Rewarding or punishing people strictly on closed stories or velocity encourages artificial splitting, dodging hard tasks, and cutting quality—polishing numbers while hurting product outcomes.

## 9. Applying the Principle in Scrum, Kanban, and XP

### Scrum: Sprint Retrospective

In Scrum, the **Sprint Retrospective** is an event for the Scrum Team to plan ways to increase quality and effectiveness. The team inspects how the last Sprint went regarding individuals, interactions, processes, tools, and the **Definition of Done**—identifying what went well, problems encountered, and how they were or were not solved. Impactful improvements can be enacted as soon as possible, even added to the Sprint Backlog for the next Sprint.

Distinguish clearly from two frequently confused events:

| Event | Central Question | Focus |
| --- | --- | --- |
| **Sprint Review** | What value did the product create, and how did environment/priorities shift? | Inspect product outcomes, collaborate with stakeholders, adapt direction |
| **Sprint Retrospective** | How can the Scrum Team improve how it works? | Inspect and adapt processes, interactions, quality, and effectiveness |
| **Daily Scrum** | How is progress toward the Sprint Goal, and how should short-term plans adapt? | Daily progress adaptation; never replaces retrospectives |

For instance, at Sprint Review, customers point out learners struggle to find courses—that is **product** feedback. At Sprint Retrospective, the Scrum Team notices pilot feedback arrived too late because users saw work only at Sprint end—so they decide to test prototypes earlier. That is a **process** improvement enabling better product feedback.

### Kanban: Flow Improvement Grounded in Observation

Kanban does not require Sprints. Teams improve continuously by reviewing their boards, flow policies, blocked items, and service reviews on a fitting cadence.

For example, seeing "In Review" chronically full prompts examining WIP limits, reviewer distribution, pull request sizes, and wait times. They try capping new pulls while reviews bottleneck, then watch cycle time and quality. The goal is improving flow **from system evidence**, not merely "keeping everyone busier."

### Extreme Programming (XP): Improving Technical Practices Too

XP emphasizes rapid feedback, quality, and safe changeability. Practices like pair programming, TDD, continuous integration, refactoring, and small releases can themselves be **inspected and tuned** when problems arise.

For example, if regressions follow integrations, the team might add automated tests on vital paths, shrink time from commit to CI feedback, and reassess after several deliveries.

**Common thread:** Whether using Scrum, Kanban, XP, or a mix, Principle 12 means keeping a practical learning loop alive and turning lessons into verifiable adjustments. You do not need to rename meetings to sound "Agile" if your current rhythm achieves that goal.

## 10. Distributed Teams and Multi-Team Environments

Remote teams can gather observations asynchronously beforehand, use shared online boards so everyone sees the same data, and keep live discussions timeboxed. Facilitators must mind time zones, speaking space, and language differences—never mistaking silence for agreement.

When multiple teams share one product, some issues **exceed one team's scope**—such as shared test environments, integration dependencies, or release sign-offs. A single-team retrospective can still document evidence and propose fixes while naming decision owners and cross-team coordination paths.

Do not escalate every issue upward or spawn unnecessary new meetings. Fix what sits within direct reach, and escalate only blockers genuinely exceeding team authority or resources.

## 11. Common Mistakes

**1. Holding retrospectives regularly with zero follow-through.** Every session replays the same complaints. Fix by reviewing last cycle's action items first, limiting new actions, and naming clear verification signals.

**2. Turning retrospectives into blame sessions.** Hunting "who caused the bug" drives concealment and stifles learning. Examine how process, info, and engineering conditions contributed; address individual accountability through appropriate channels.

**3. Listing too many action items.** Long lists leave nothing enough time or ownership. Pick one or two high-impact, feasible changes per cycle.

**4. Jumping to solutions before understanding causes.** Every communication hiccup turns into "add 30 minutes to daily meetings." If missing decision owners caused the delay, extra meetings only add interruptions.

**5. Measuring activity instead of results.** Meeting counts, suggestion counts, or recorded action counts do not prove lead time fell or quality rose. Measure shifts in the original problem plus side effects.

**6. Discussing only negatives.** Ignoring what works risks accidentally dropping helpful habits. Also ask "what helped us succeed that we should keep?"

**7. Waiting until project end to reflect.** By then, most chances to correct course are gone. Reflect on a steady rhythm and also after major incidents or shifts.

**8. Treating one retro format as mandatory.** Contexts differ. Vary facilitation formats, durations, or input methods as long as learning yields clear behavior changes.

**9. Changing too much at once.** Altering WIP, story slicing, meeting cadences, and Done criteria all in the same week obscures which change helped. Run small, observable trials with clear context.

## 12. Case Exercise

An e-commerce team repeatedly ends Sprints with many "nearly done" items. Over the last three Sprints, QA finds integration bugs right at the end. Teammates note:

- Developers wait until features feel "big enough" before opening pull requests.
- Testers receive testable builds only on the second-to-last day.
- Several discount-rule questions wait days for timely decisions.
- Past retrospectives wrote "need better communication," with no concrete change.

**Question 1:** Which three root causes or bottlenecks do these observations suggest?  
**Question 2:** Propose **one** concrete improvement experiment for next Sprint.  
**Question 3:** Who must participate, what signals will you watch, and when will you decide to keep or adjust?  
**Question 4:** What should the team do if the main cause is missing someone empowered to decide discount rules?

### Suggested Analysis

Three intertwined issues stand out: **oversized work batches with late integration**, **late testing**, and **waiting on business decisions**. Because they reinforce each other, inspect real item data to separate root causes from symptoms.

One viable experiment:

> "Next Sprint, slice discount-rule changes into testable increments; open small pull requests and run integration tests as soon as each slice is ready rather than waiting until Sprint end."

Assign one champion to prompt smaller slicing and one person to align clarifications with the Product Owner or business rep. Watch **review wait times, when integrated builds reach QA, late-Sprint integration defects**, and whether items meet the Definition of Done.

At next Sprint Retrospective, verify whether the experiment actually ran, what shifted, and any side effects. If unavailable decision-makers remain the core blocker, establish clear response expectations and **escalate the organizational impediment**—asking engineers to hold more meetings cannot fix missing authority.

### Self-Practice: Turn Vague Wishes Into Experiments

Rewrite these three statements as experiments with a champion, timeframe, and evaluation signals:

1. "We need better communication."
2. "Code reviews must be faster."
3. "We need fewer production bugs."

Example for #2: "For the next two weeks, the team will reserve a short daily review window and prioritize oldest waiting PRs; one member tracks wait time from review request to first response. Next retrospective checks the trend to keep or adjust." This is an **experimental hypothesis**, not a permanent rule requiring daily review blocks everywhere.

## 13. Quick Pre-Close Check for Any Retrospective

Verify five questions:

1. **Is it grounded in concrete evidence?** Which cases, outcomes, or data did we examine?
2. **Do we understand causes well enough to act?** Which assumptions remain unverified?
3. **Is there a small, feasible change?** What will look different in upcoming work?
4. **Are champion and review date named?** Who ensures the action isn't forgotten?
5. **Can we tell whether it succeeded or failed?** What signs or measures will we watch?

The principle **"Reflect regularly and adjust"** turns continuous improvement into concrete action: **observe honestly, learn together, test a deliberate change, and check impact**. Products improve through user feedback; **how the team builds the product** must likewise improve through feedback from the people doing the work.
