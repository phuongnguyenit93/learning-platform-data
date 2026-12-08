# Relative Estimation with Story Points and Reference Items

In an Agile project, a team needs to decide which work to pull into a Sprint, which items need splitting, and within what timeframe the remaining scope might be delivered. However, software development is not repetitive work with fixed durations: requirements may be unclear, integrations may uncover bugs, and a design approach may not perform as expected. Trying to answer every question with an exact person-hour figure right from the start risks creating a **false sense of certainty**.

**Relative estimation** evaluates how large or small an item is **compared to already-understood items**. Many teams use **story points** as a conventional unit and choose **reference items (reference stories)** to maintain a shared comparison scale. The main goal is to support discussions about scope, complexity, uncertainty, and the ability to deliver value.

This lesson belongs to the **Estimation and Forecasting** chapter of the **AGILE_DEVELOPMENT** module. It connects with user stories, the Product Backlog, Scrum, Kanban, XP, early feedback, and workflow metrics. Story points are **an optional tool**, not a mandatory requirement of the Agile Manifesto or the Scrum Guide.

After this lesson, learners will be able to distinguish estimation from forecasting; establish an internal story-point scale; select reference items; facilitate Planning Poker; split oversized stories; use completion data for conditional forecasting; and avoid using points to evaluate individual productivity.

## 1. Distinguishing Estimation, Forecasting, and Commitment

| Concept | Question to answer | Illustration |
| --- | --- | --- |
| **Estimate** | How relatively large or difficult is this item? | "The new story is closer to the 5-point benchmark than the 3-point benchmark." |
| **Forecast** | Given actual data and current assumptions, what range of outcomes is plausible? | "The remaining scope may take roughly two to three Sprints if major conditions do not change." |
| **Commitment** | Which goal or standard does the team take responsibility for pursuing? | "The Sprint Goal is to help learners resume study from saved progress." |

Story points are not a delivery deadline. Neither is a forecast an unconditional commitment, because it depends on capacity, scope, quality, and unexpected variations.

In Scrum, the official commitments are the **Product Goal** for the Product Backlog, the **Sprint Goal** for the Sprint Backlog, and the **Definition of Done** for the Increment. Scrum does not require estimation with story points.

### Why Is Asking Only "How Many Hours?" Often Insufficient?

For example, a UI change showing learning progress might take very little coding time, yet the team still needs to:

- Clarify what counts as "completed" for a learning step.
- Identify which API returns progress data and how legacy records are handled.
- Check behavior during network loss, page reloads, and signing in on another device.
- Complete testing, integration, and quality requirements.

If the team only estimates UI coding time, they miss the work needed to produce an **Increment meeting the Definition of Done**. Relative estimation encourages asking **how the new item differs from items already completed**, helping surface those assumptions.

Hour estimates are not always wrong. When work is stable or detailed scheduling is needed, time estimates remain useful. What matters is **never treating an initial estimate as an indisputable fact**, or secretly converting story points into hours.

## 2. What Do Story Points Reflect?

A **story point** is a conventional unit often used by teams to express the **relative size of a Product Backlog Item**. When comparing items, a team may consider:

1. **Volume of work required:** UI, business logic, data, integration, testing, and finishing work.
2. **Complexity:** Number of component interactions, edge cases, tricky rules, or unfamiliar design.
3. **Uncertainty and risk:** Unknowns that might alter the implementation approach or require extra verification.

These are commonly weighed factors, **not a standardized scoring formula**. Some teams lean more toward total work size; others weigh uncertainty more heavily in comparisons. What matters most is **sharing the same convention and keeping it stable enough to yield useful data**.

### What Story Points Are Not

| Misconception | Why is it incorrect? |
| --- | --- |
| **1 point = 1 hour or 1 day** | Points have no fixed time unit; the same item can face varying execution conditions |
| **5 points means exactly 5 times harder than 1 point** | The scale expresses relative relationship, not a physical measurement with exact absolute ratios |
| **An individual's score** | Points reflect work size from the team's perspective, not individual achievement |
| **A universal cross-team metric** | Each team picks different benchmarks and conventions, so direct comparison is invalid |
| **A measure of product value** | Completing many points does not prove users achieved the desired outcome |
| **Priority level** | A 2-point bug fix may be more urgent than an 8-point feature; ordering depends on value and risk |

For instance, two 5-point stories may take different actual calendar times. That is not necessarily an error: the question is **whether across many items, the estimation approach helps the team plan and discuss uncertainty better**.

## 3. Reference Items Help the Team Use the Same Yardstick

A major issue with story points is that **a number by itself lacks context**. To one person, 3 points might mean editing one screen. To another, 3 points includes API and integration tests. If both say "3," apparent agreement can hide differing views of scope.

A **reference item** is a piece of work whose **value, boundaries, completion criteria, and relative size** the team clearly understands, used as a benchmark for new items. Completed items backed by real experience usually make the best benchmarks.

A good reference needs:

- **Clear scope:** Which scenarios are included and excluded?
- **Clear value or purpose:** What capability do users gain afterward, or what risk is reduced?
- **Clear verification:** Acceptance criteria and quality standards were applied.
- **Representative of real team work:** Do not pick an exotic edge example.
- **Easy to remember and compare:** Members can say "the new story is like benchmark A, plus sync B."
- **Relatively stable:** Do not change a benchmark's point value after every estimation session.

### When No History Exists Yet

A new team can select a few stories **well understood by all members** as temporary benchmarks. Their points are a starting convention, not proven data. Once the team has completed Increments, use real experience to review benchmarks or replace ones that are no longer representative.

Do not copy another team's scoring table wholesale. A 5-point item on a UI-focused team can look very different from a 5-point item on a team operating a heavily integrated backend system.

## 4. Building a Reference Scale for an E-Learning Team

A common scale is **1, 2, 3, 5, 8, 13, 21**, with wider gaps as size grows. This resembles Fibonacci, yet **is not mandatory**: teams may use T-shirt sizes (XS/S/M/L/XL), a 1–5 scale, or another approach.

Suppose an e-learning platform team agrees on these **illustrative examples**:

| Points | Reference item | Scope and assumptions |
| ---: | --- | --- |
| **1** | Display save-progress success/failure notification | Uses existing API, finalized copy; simple state testing |
| **2** | Filter lesson list by status | Status data already exists; requires UI and filter testing |
| **3** | Display lesson progress after each step | Progress API is stable; includes reload and display testing |
| **5** | Resume lesson at saved position on the same device | Requires save/read, basic network error handling, integration tests |
| **8** | View synced progress on a second device | Adds stale-data rules, conflict handling, and multi-device testing |

**This is not a standard scoring table for the software industry.** A team with existing APIs and strong test suites might rate a change smaller. A team integrating an external system for the first time might rate it larger.

### How to Document a Benchmark

~~~text
ID: REF-05
Name: Resume lesson from saved position
Conventional points: 5
Beneficiary: Returning learner with an in-progress lesson
Includes:
  - One account and one device
  - Save, retrieve, and display confirmed position
  - Common network errors and integration tests
Excludes:
  - Sync across multiple devices
  - Full offline study mode
Reason selected:
  The team completed this slice and clearly understands its scope
~~~

You do not need a benchmark for every single number. Usually a few **well-understood small, medium, and large benchmarks** are enough to start. When very different work arises, add benchmarks for specific integration or research patterns.

### Why Must a Reference Keep an "Excludes" Section?

"Save progress" could mean storing one field in an existing API, or it could include offline mode, multi-device sync, and conflict resolution. Without explicit boundaries, the same story title leads to vastly different estimates. A good reference item clarifies **what is actually being compared**.

## 5. Step-by-Step Relative Estimation

~~~mermaid
flowchart TD
    A["Select Product Backlog Item to discuss"] --> B["Clarify value, scope, and acceptance criteria"]
    B --> C["Choose closest reference story"]
    C --> D["Members assess independently"]
    D --> E{"Significant divergence?"}
    E -->|Yes| F["Discuss assumptions, dependencies, and risks"]
    F --> G{"Need splitting or research first?"}
    G -->|Yes| H["Split slice / bounded spike"]
    H --> B
    G -->|No| C
    E -->|No| I["Record estimate level and key assumptions"]
    I --> J["Use for planning, update from feedback"]
~~~

### Step 1 — Confirm the Story's Purpose

Example:

> As a learner with an unfinished lesson, I want to return to the exact saved position so I do not have to repeat parts I have already completed.

The team asks: Does "position" mean lesson, chapter, or video timestamp? Saved on one device or multiple? When offline, what notification appears? Are there business rules tied to certificates and quiz scores? These are questions about **required behavior**, not debates over points.

### Step 2 — Compare Against Nearest Benchmarks

For the story above, the team looks at **REF-03** (display progress) and **REF-05** (resume from saved position):

- If it only displays existing data, the item may sit near the **3-point** tier.
- If it involves saving, reading back, error handling, and integration testing, it may sit near **5 points**.
- If it adds multi-device sync and conflict-resolution rules, it may move toward **8 points or higher**.

### Step 3 — Give Independent Assessments

Participants choose their relative level before seeing others' choices. This reduces the risk of anchoring on the first speaker or the most senior person.

### Step 4 — Explore Divergence

Suppose three people pick **3, 5, and 8**. The person picking 3 may think the API already handles all logic; the person picking 8 knows the API does not handle legacy records. Discuss **scope and risks** before settling on points.

Do not average \( (3+5+8)/3 \) and round just to end the meeting. Averaging does not resolve differences over requirements.

### Step 5 — Record the Decision Concisely

~~~text
Item: Resume from saved progress
Team estimate: 5 points
Reference: REF-05
Includes: Single device, read/save progress, common network errors
Excludes: Multi-device sync, full offline study
Watch item: API latency under high concurrent learner load
Decision: Verify API before expanding scope
~~~

The **primary value** of these steps is that the team achieved **shared understanding of the story**; the point number is merely an aid for planning.

## 6. Planning Poker: Smart Discussion from Differing Points

**Planning Poker** is a collaborative estimation technique. Each member picks a card or relative rating privately, then all reveal simultaneously. When spreads appear, the group explains why and can re-vote after clarifying.

A suggested round:

1. A domain expert or Product Owner introduces **the user, value, and acceptance conditions**.
2. Developers and testers ask about dependencies, constraints, data, and the Definition of Done.
3. The group identifies suitable reference items.
4. Each person chooses a point card **independently**.
5. Reveal simultaneously; high and low voters explain **what they are assuming**.
6. If major uncertainty remains, the team decides to split the story, run a spike, or ask domain owners.
7. Once clear enough to plan, record a relative size and the rationale.

### Illustration: Three Views of the Same Story

| Person | Initial estimate | Underlying understanding |
| --- | ---: | --- |
| Developer A | **3** | "The API already saves progress; we only need to display it." |
| Developer B | **5** | "We must handle restoring position and errors on page load." |
| Tester | **13** | "I am counting multi-device conflicts and offline data cases too." |

The team confirms **current scope is single-device, online, handling common network errors**. Offline sync moves to a separate item. Points are re-evaluated against the 5-point benchmark, and the team adds acceptance criteria for failed saves.

**Key outcome:** The team caught a scope disagreement **before writing code**. That is usually a bigger benefit than picking the final number itself.

### When to Stop Debating?

If the difference between adjacent tiers **does not change any decision**, pick a reasonable convention and move on. If the divergence stems from data risks, unverified integrations, or business rules that could alter design, resolve the root cause.

Planning Poker **does not need formal unanimity at all costs**. Longer meetings do not automatically make forecasts more accurate.

## 7. Running Example: Estimating an E-Learning Platform Backlog

Suppose the Product Goal is:

> New learners can start, complete their first lesson, and reliably resume learning from saved progress.

The team agreed on the reference items in section 4. The numbers below **only illustrate the hypothetical team's conventions**.

| ID | Product Backlog Item | Nearest benchmark | Illustrative points | What still needs clarification |
| --- | --- | --- | ---: | --- |
| PBI-11 | Learner filters lesson list by study status | REF-02 | **2** | Rule defining "in progress" |
| PBI-12 | Learner views updated progress after each step | REF-03 | **3** | Refresh behavior upon completion |
| PBI-13 | Learner resumes saved position on same device | REF-05 | **5** | Network failures and legacy progress data |
| PBI-14 | Learner opens a second device and sees synced progress | REF-08 | **8**, tentative | Conflict resolution rules |
| PBI-15 | Learner studies offline for days and then syncs | Larger than REF-08 | **Not reliable yet** | Data protection, content download, conflicts, sync |

### Why Is PBI-13 Larger Than PBI-12?

PBI-12 mainly reads data, displays it, and checks status. PBI-13 adds saving, reading back, synchronizing state between UI and API, handling network errors, and regression testing. Thus, on the **example team's scale**, PBI-13 sits closer to the 5-point benchmark.

However, if a stable library already solved position restoration cleanly, the estimate could be smaller. **A feature's name does not dictate its points.**

### Why Shouldn't PBI-15 Just Be Assigned 21 Points to "Move On"?

Not only because it is big, but because key business choices are unresolved:

- When device A completes step 5 while device B is offline at step 3, what should the synced result be?
- Can learners intentionally revisit an old lesson and overwrite a lower position?
- Do course materials have download limits or licensing restrictions?
- After many days disconnected, are cached data and login sessions still valid?

Those answers could change architecture, UX, and testing. A **bounded technical experiment**, paired with story splitting, is far more useful than a large number concealing uncertainty.

### Points Do Not Determine Priority Order

PBI-11 being 2 points does not mean it must precede 5-point PBI-13. If many learners **lose completed progress**, improving save reliability may deliver far more value than filtering the lesson list. In Scrum, the **Product Owner** is accountable for ordering the Product Backlog by value and context; estimates are only one input.

## 8. Oversized Stories, Missing Information, and Splitting Techniques

### When Is a Story Too Big?

Common warning signs:

- One story bundles multiple roles, flows, and channels.
- It takes multiple weeks or workstreams before anything usable exists.
- Members give widely divergent points due to differing scope assumptions.
- Unclear dependencies or untested integrations exist.
- No independent completion criteria can be defined for a small piece.

For example, "build a complete offline progress-sync system across all devices" is an **oversized scope**. The team can split it:

1. Learner sees saved progress on their active device.
2. Learner resumes the lesson on the same device when online.
3. Learner sees confirmed progress on a second device when both are online.
4. Learner receives a clear notice when changes have not synced yet.
5. Learner syncs a bounded offline content scope under verified rules.

Slices should cut through UI, logic, and data **enough to deliver useful behavior**, rather than splitting into disconnected "database, API, frontend" tasks. Still, never defer **mandatory security, consistency, or data-loss safeguards** merely to make the first slice look smaller.

### Spikes to Reduce Uncertainty Before Estimating Further

A **spike** is a purposeful, timeboxed research or experimentation activity, used when a critical technical question cannot be answered through discussion alone.

~~~text
Goal:
  Test progress-sync capability between two devices.
Question:
  Does an older update overwrite newer progress?
Scope:
  Test environment, sample data, no production feature release.
Result:
  Evidence, risks, recommended rules, viable options,
  updated estimates for the deliverable product work.
~~~

The main output of a spike is **knowledge and decisions**. Do not call a research spike a feature-delivering Increment if it has not produced usable product work meeting quality standards.

### Do Not Add Points Instead of Clarifying

If estimators do not know whether a story touches one system or several, tacking on 5 buffer points just turns **vague scope into an even vaguer number**. State the question, the impact of the answer, and how to verify it. Only after gathering evidence should the team decide to merge, split, or re-estimate.

## 9. When Should an Estimate Be Revisited?

Certain changes can alter a story substantially:

- Product Owner and Developers clarify **acceptance criteria**, expanding or shrinking scope.
- A **new dependency** or previously unknown data issue appears.
- Spike results confirm an implementation pivot is required.
- The story is split into new slices.
- Underlying architecture changes, making old benchmarks unrepresentative.

Always **record the reason for adjusting** rather than merely changing the number—for example: "From 5 to 8 due to adding multi-device sync." For unstarted stories, updating to match revised scope makes sense.

Conversely, **do not alter the points of a completed story just to match actual elapsed time**. If a 5-point story took many days because the test environment kept failing, analyze the bottleneck and fix the environment. Rewriting past points corrupts historical data.

Story points are an **estimate at a specific moment of understanding**, not a final verdict on actual time.

## 10. From Story Points to Conditional Forecasting

Some Scrum teams use **velocity**—commonly understood as the sum of points for items **completed to the Definition of Done within a Sprint**—to support internal forecasting. Velocity is **not a mandatory Scrum metric**.

### Example Across Three Completed Sprints

Suppose the same team has this data:

| Sprint | Total points for items meeting DoD |
| --- | ---: |
| A | 18 |
| B | 21 |
| C | 23 |

Simple average:

\[
\bar v = \frac{18+21+23}{3} = \frac{62}{3} \approx 20.7 \text{ points/Sprint}
\]

If remaining refined items total **34 points**, raw division gives:

\[
\frac{34}{20.7} \approx 1.64 \text{ Sprints}
\]

You cannot promise "finished in exactly 1.64 Sprints." A cautious phrasing might be **roughly two to three Sprints**, provided scope, estimation conventions, capacity, and risks do not shift substantially. This range is only an **illustrative judgment**, not a probabilistic confidence interval derived from three data points.

### Assumptions to Make Explicit When Forecasting

| Assumption | What happens if it no longer holds? |
| --- | --- |
| Team keeps the same story-point benchmarks | Old velocity compares poorly to current points |
| Headcount and product time allocation stay fairly stable | Completion capacity may rise or fall |
| Few unplanned incidents interrupt work | Capacity available for backlog items shrinks |
| Stories are split small and clear enough | Total points may shift after refinement |
| Definition of Done is upheld | Skipping tests inflates numbers while lowering quality |
| External dependencies are ready | Active work may wait longer than projected |

A useful forecast includes **scope, data baseline, assumptions, uncertainty level, and update timing**. For more reliable probabilistic estimates, teams need more empirical data and proper methods—not just the last three Sprints plus an arbitrary percentage.

### How Are Items Not Meeting DoD Counted?

Never count partial points for an unfinished story as if a completed Increment existed, just because "80% of code is written." To improve predictability, split oversized items before starting, track work in progress, and monitor blocked time. Point counting must follow **one consistent convention**.

## 11. When Workflow Data Is More Useful Than Points

Story points are **an optional tool**, not an Agile requirement. In some contexts, teams forecast better using these measures:

| Metric | Interpretation | Note |
| --- | --- | --- |
| **Throughput** | Number of items completed per agreed time period | Useful when items are split relatively small and consistently |
| **Cycle time** | Time from starting execution until completion | Requires agreed start and end points |
| **Lead time** | Time from intake milestone until delivery | May include waiting before active work starts |
| **WIP** | Number of items in progress concurrently | Too much WIP can slow everything down |
| **Blocked time** | Duration an item cannot progress due to dependencies or decisions | Exposes bottlenecks that points do not fully capture |

In Kanban, a team handling many small, fairly uniform requests can use cycle time and throughput distributions to forecast. If the system contains widely varying sizes, splitting or classifying items can be more useful than a heavy scoring ceremony.

**The choice of forecasting method should depend on whether it improves decisions**, not on which tool is deemed "more Agile."

## 12. Story Points in Scrum, Kanban, and XP

### Scrum: Supporting Sprint Planning, Not Replacing the Sprint Goal

In Scrum, the **Product Owner** is accountable for managing and ordering the Product Backlog to maximize product value; **Developers** select Product Backlog Items for the Sprint in discussion with the Product Owner and plan the work. Story points, if used by the team, are one input when discussing capacity and size.

The **Sprint Goal** remains the Sprint's shared objective, not a point quota to hit. If new uncertainty emerges, Developers can negotiate scope with the Product Owner to protect the Sprint Goal. Never pressure a team to take on points beyond capacity by lowering Definition of Done standards.

### Kanban: Comparing Size and Controlling Flow

Kanban focuses on making workflow visible, limiting WIP, and managing flow. A Kanban team may use story points if helpful for work selection, or skip point estimation and forecast using completed-work history.

What matters is **work that is small, clear, pullable across stages, and generates feedback**, not having a mandatory point column on the board.

### XP: Increasing Reliability of Technical Feedback

**Extreme Programming (XP)** practices such as TDD, pair programming, continuous integration, and refactoring help teams catch problems close to coding time and reduce integration risk. Consequently, estimating similar future changes can become easier.

However, having more tests or experience **does not automatically cut every remaining story's points in half**. The team must assess which items' actual scope and difficulty were affected by technical improvements.

## 13. Anti-Patterns When Using Story Points

| Anti-pattern | Problem | Improvement |
| --- | --- | --- |
| "1 point = 8 hours" | Turns points into disguised person-hours | Use points for relative comparison; forecast dates using empirical data |
| Comparing points between individuals | Encourages gaming and metric inflation | Evaluate collaboration, quality, and shared outcomes |
| Comparing velocity across teams | Benchmark scales differ | Never use points as a cross-team standard metric |
| Automatically giving unclear stories 8 extra points | Hides unknowns | Split the story, confirm scope, or run a spike |
| Scoring based on feature title alone | Misses rules, dependencies, and acceptance criteria | Ask about behavior and compare to well-bounded benchmarks |
| Averaging divergent Planning Poker votes | Fails to resolve differing assumptions | Ask highest and lowest voters about scope |
| Changing past points to fit actual duration | Distorts historical data | Keep history intact; note reasons for variance |
| Forcing more points by skipping testing | Velocity rises while quality drops | Uphold Definition of Done and quality guardrails |
| Treating big points as big value | High output may yield zero user outcome | Prioritize by Product Goal and user evidence |
| Debating small point differences endlessly | High decision overhead | Stop once understanding suffices for the next step |
| Using points to promise exact dates | Ignores variance and emergent work | Forecast in ranges, state assumptions, and update |

### Recognizing When to Drop or Simplify Points

If a team spends heavy time scoring yet forecasts do not improve, backlog items remain oversized, or users still get slow feedback, review the process. You can keep a few benchmarks to clarify scope, shift to throughput/cycle time, or simply categorize stories as small/medium/large.

**Agile cares about adaptability and delivering value**, not preserving an estimation ritual at any cost.

## 14. Practice Exercise: Building Benchmarks and Estimating for a Team

**Context:** An e-learning platform has login, lesson lists, and a basic progress API. The Product Goal is to help new users reliably start and complete their first lesson.

### Task A — Select Reference Benchmarks

The team selects three benchmarks:

| Benchmark | Item | Illustrative points |
| --- | --- | ---: |
| **R1** | Display save success/failure message using existing API | 1 |
| **R2** | Display progress after each step, with page-reload testing | 3 |
| **R3** | Restore saved position on one device upon returning | 5 |

For each benchmark, add: **included scope, exclusions, acceptance criteria, testing approach, and known risks**. Learners may pick other benchmarks if contextually sound and consistent.

### Task B — Estimate Four New Stories

| Story | Questions to discuss before picking points |
| --- | --- |
| **S1:** Filter lesson list by study status | Is data available? What does "in progress" mean? |
| **S2:** Notify when progress fails to save due to network loss | Does UI have a pending state? Are retries in scope? |
| **S3:** View synced progress on a second device | What are stale/fresh data rules and concurrent update rules? |
| **S4:** Watch video offline and sync progress days later | Are there licensing limits, storage caps, access checks, and conflicts? |

**Conditional solution hints:** S1 might sit near 2–3 points if data is ready. S2 might sit near 3–5 if error handling is included. S3 might sit near the 8-point tier or require splitting by sync rules. S4 lacks clarity for reliable numbering; consider a spike or slicing.

These levels are **not the single right answer for every team**. What matters is comparison reasoning and surfacing uncertainty.

### Task C — Try a Planning Poker Round

Three members vote on S3:

~~~text
Person A: 3 points — only thinking of reading saved progress.
Person B: 5 points — includes sync flow and integration testing.
Person C: 13 points — includes offline mode and complex conflict handling.
~~~

Roleplay the team in order:

1. Identify which behaviors each person is picturing.
2. Ask the domain owner which rules are mandatory in the first slice.
3. Separate offline requirements if not needed immediately.
4. Pick a fitting benchmark and re-evaluate.
5. Record open questions and who owns finding the answers.

The **goal** is not instant numerical agreement, but shared understanding of a **verifiable, completable product slice**.

### Task D — Conditional Forecast

The team's last three Sprints finished **18, 21, and 23 points**, and the backlog under review has **34 points** left.

1. Calculate average completed points per Sprint.
2. Calculate Sprint count via raw division.
3. State at least three assumptions that could change the forecast.
4. Propose how to communicate the forecast to stakeholders without turning it into a fixed-date promise.
5. Identify what data to observe after the next Sprint to calibrate the forecast.

**Hints:** Average is roughly 20.7 points/Sprint; raw division is roughly 1.64 Sprints. You can present a preliminary forecast of two to three Sprints with risks and conditions, then revisit scope and actual capacity. Never cut testing just to hit the number.

## 15. Responsible Story-Point Checklist

- [ ] The story has a clear **beneficiary or risk-reduction value**.
- [ ] Inclusions, exclusions, and acceptance criteria are clear enough for discussion.
- [ ] The team maintains suitable **reference items** with documented boundaries.
- [ ] Members use **one consistent point scale**.
- [ ] Major disagreements are discussed via **assumptions and risks**, not job titles.
- [ ] Oversized stories are considered for **slicing** or a prior spike.
- [ ] Points are never hard-converted to hours or used as **individual KPIs**.
- [ ] Forecasts use **Definition of Done completion data** and state assumptions.
- [ ] The team protects quality and inspects **user outcomes**, not just velocity.
- [ ] A plan exists to review whether the estimation approach remains useful after a few cycles.

A checklist is a conversation prompt, not a rigid approval gate. If a valuable item cannot yet be estimated, the sensible step is to **clarify and reduce uncertainty**, not drop it from the Product Backlog.

## 16. Review Questions

1. How does relative estimation differ from person-hour estimation?
2. What types of factors do story points typically weigh, and why do they not equate to days?
3. Besides title and points, what details does a good reference item need?
4. Why can a 5-point story in Team A differ from a 5-point story in Team B?
5. When Planning Poker yields 3, 5, and 13, what should the team discuss before finalizing?
6. Why does splitting by database, API, and UI rarely create good user stories?
7. When offline conflict handling is unknown, should the team add buffer points or verify first?
8. Story points assist Product Backlog ordering, so why do they not dictate priority?
9. What assumptions and limitations apply when using velocity to forecast?
10. Should a story not meeting the Definition of Done receive partial completion points?
11. When are throughput or cycle time more suitable than scoring story points?
12. Does Scrum require story points or Planning Poker?
13. What shows that relative estimation helped the team **get earlier feedback and deliver better value**?

**Remember:** **Story points** are a conventional unit helping teams compare work size; **reference items** make that convention concrete through examples with well-understood scope, risk, and quality. The value of relative estimation lies in **building shared understanding, surfacing uncertainty, and splitting work into deliverable parts**, not in scoring lots of points. Forecast with completed-work data, make assumptions explicit, and continually verify against user outcomes so Agile stays focused on value rather than numbers.
