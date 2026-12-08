# The Purpose of Estimation in Communication and Planning

"How long will this feature take?" is one of the most common questions in software development. If a developer answers "about two weeks," stakeholders may interpret that as a **firm promise**. Meanwhile, the person answering might only be picturing the coding work, without accounting for business clarification, testing, integration, waiting for approval, and deployment. Two weeks later, everyone is disappointed even though they used the exact same number.

A more useful conversation starts with these questions: **What are we estimating? What decision does it inform? What assumptions must hold? What do we not yet know? Can we reduce scope, split the work, or learn more before making a commitment?**

In Agile, **estimation is a tool to support communication, surface uncertainty, and inform planning decisions**. It helps a team compare options, uncover risks, anticipate capacity, and align expectations. Estimation is not a certain measurement of the future, is not automatically a delivery deadline, and does not prove that an item is valuable just because it has a number attached.

This lesson belongs to the **Estimation and Forecasting** chapter of the **AGILE_DEVELOPMENT** module. It situates estimation within an adaptive work cycle: understanding user value, clarifying user stories and the backlog, choosing coordination cadences with Scrum or Kanban, sustaining delivery capability through XP practices, observing workflow, and updating forecasts when new feedback arrives.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain **what decisions and conversations estimation serves** in Agile software development.
- Distinguish between **estimate, forecast, goal/target, deadline, and commitment** without conflating them in communication.
- Distinguish between **work size, effort, elapsed time, capacity, and value**.
- Describe how to use estimation to clarify assumptions, risks, dependencies, and the level of uncertainty of a Product Backlog Item.
- Appropriately compare approaches such as relative estimation, story points, T-shirt sizing, ranges, throughput, and forecasts based on historical data.
- Construct a **conditional forecast**, stating its calculation method, assumptions, and limitations, instead of promising a falsely precise completion date.
- Discuss plans with the Product Owner, Developers, stakeholders, and operations owners while protecting quality.
- Recognize anti-patterns such as using velocity to score individuals, forcing consensus, inflating estimates, or spending too much time on numbers that inform no decision.

## 2. What Is Estimation and How Does It Differ from Other Concepts?

### 2.1. Estimation Is Not Precisely Measuring Something That Has Not Happened

An **estimate** is an informed judgment about an uncertain quantity, based on current understanding and assumptions. In software, the subject of an estimate may be:

- The **relative size** of an item compared to familiar items.
- The **effort** required, such as total person-hours or person-days.
- The **duration** of a piece of work under specific conditions.
- The expected **cost/resources** for a solution.
- The **uncertainty or risk**, such as how scope might change when testing a partner API.

Estimate accuracy depends on information quality, work repeatability, experience with the system, and stability of conditions. Software work often involves discovery: sometimes implementation itself reveals problems no one knew existed.

**Example:** "Integrating the payment gateway is about 8 person-days" might omit waiting for account provisioning, confirming API contracts, handling retries, and checking reconciliation. Without clarifying the unit and boundaries, the number is insufficient for release scheduling.

### 2.2. Estimate, Forecast, Goal, Deadline, and Commitment

| Term | Question it answers | Example | What to keep in mind |
| --- | --- | --- | --- |
| **Estimate** | What is the size, effort, or uncertainty of this work? | "This slice is about 5 points on the team's scale." | Points are an internal measure and do not automatically convert into days. |
| **Forecast** | Given current data, capacity, and assumptions, what is likely to happen and within what range? | "Completing the remaining 20 items will likely take about 4–6 weeks under the stated scenarios." | Must specify data, scope, and conditions; not a promise. |
| **Goal/target** | What outcome does the team want to achieve? | "Help learners resume an in-progress lesson in the next release." | Sets priority direction; user outcomes matter more than item count. |
| **Deadline** | What date is an external constraint or needs to be managed? | "The campaign starts on June 30." | May be fixed for legal or business reasons; scope and approach must adjust around the constraint. |
| **Commitment** | What do the people involved genuinely agree to take responsibility for? | "The team commits to pursuing the Sprint Goal and working according to the Definition of Done." | Must state the exact content and conditions of the commitment, not infer it from an estimate. |

A fixed deadline **does not make an estimate more certain**. It only changes how scope, approach, readiness, and contingency plans are chosen. Conversely, if a meaningful commitment is needed, the parties must agree on expectations, decision-making authority, and how to respond when assumptions change.

### 2.3. Effort Differs from Calendar Time

Suppose a change requires:

- 2 person-days of development;
- 1 person-day of testing;
- 0.5 person-days of deployment support.

Total assumed effort is **3.5 person-days**. However, if the team must wait three days for a test environment and the reviewer is only available next week, **elapsed time from start to completion** can be much longer.

Distinguish between:

| Measure | Meaning |
| --- | --- |
| **Effort** | Total amount of time people actively spend working, depending on scope and counting rules. |
| **Elapsed time** | Calendar interval between two defined milestones; includes various waiting periods. |
| **Cycle time** | Time an item takes from the team-defined start of active work to the team-defined completion milestone. |
| **Lead time** | Time from when a request or commitment is accepted until completion, according to the team's flow definition. |
| **Capacity** | Ability to process work within a period, after accounting for leave, support, incidents, and other duties. |

The terms *lead time* and *cycle time* may be used with different boundaries across measurement systems; always state the **start and end points** explicitly before using the metrics. An effort estimate alone is not enough to derive a delivery date without considering capacity and queues.

## 3. First Purpose: Creating Dialogue and Shared Understanding

### 3.1. Numbers Are Valuable When They Expose Differences in Judgment

A Product Backlog Item titled "Log in with a third-party account" is assessed by three people:

- Person A: **3 points**, thinking it only requires adding a button and calling an existing authentication library.
- Person B: **8 points**, remembering that account merging and access permissions must be handled.
- Person C: **13 points**, worried about differences between two identity providers and testing in a real environment.

The most useful step is not averaging the points. **The divergence is a signal that the three people understand the scope and risks differently.** After discussing, the team can split the work:

1. Verify account-merging rules and privacy requirements.
2. Pilot integrating one provider in a small scope.
3. Add error handling, existing-account handling, and edge cases.
4. Select the first verifiable slice, then re-estimate if a number is still helpful.

Without asking "how big is this work?", those differing assumptions might only surface after implementation has already started.

### 3.2. Planning Poker and Differing Perspectives

*Planning Poker* is a conversation technique commonly used with relative estimation: everyone reviews the requirement, selects an assessment independently, reveals simultaneously, and then discusses major differences. The goal should be to **uncover missing information** and reach sufficient shared understanding, rather than debating for multiple rounds to win an "exact right" score.

A short session might go like this:

> **Product Owner:** "The goal is convenient sign-in for learners. This slice only supports one account provider."
>
> **Developer 1:** "I think 3 points because the UI part is fairly small."
>
> **Developer 2:** "I chose 8 points because we need to decide what happens if the new account's email matches an existing account's email."
>
> **Tester:** "I also have a question about what the system displays when the provider denies access permission."
>
> **Whole team:** "Let's verify the account-merging rule first, then split the slice and re-evaluate."

Less experienced members must also have the opportunity to voice assumptions. If someone in authority says "5 points is enough, write it down," estimation can **lose information**, defeating its conversational purpose.

### 3.3. Questions That Are Often More Useful Than "How Many Points?"

- What are the completion criteria and required quality standards?
- Are there edge cases, security concerns, or data issues that have not been clarified?
- Have we done similar work before? How is this different?
- Is the biggest dependency another person, an external system, or a business decision?
- What would cause the current estimate to be significantly off?
- Can we split the work into a smaller slice to get early feedback?
- Do we need a technical experiment (*spike*) or a user conversation before estimating further?
- If priority is already clear and the item is very small, do we really need another estimation session?

**Good estimation increases shared understanding.** Achieving shared understanding without a number can still be a better outcome than a hyper-detailed number lacking foundation.

## 4. Second Purpose: Supporting Backlog Selection and Ordering

### 4.1. Comparing Value, Size, and Risk

Development resources are always finite. The Product Owner and team must weigh **what is worth doing first** when competing needs exist. Estimation is one input supporting comparisons of **relative size or opportunity cost**, alongside:

- Expected user value and product goals.
- Urgency, timing usefulness, and cost of delay.
- Security, legal, operational, and quality risks.
- Uncertainty in demand and solution.
- Dependencies, splittability, and early learning.
- The team's actual capacity.

Suppose there are two options:

| Item | Assumed value | Estimated relative size | Questions to ask before prioritizing |
| --- | --- | --- | --- |
| A: Show total checkout cost before confirmation | High; user feedback mentions unclear fees | Small to medium | Are fees calculated accurately for every address? Can we test a small slice? |
| B: Build an advanced customizable UI template system | Unclear because few users requested it | Large | Is there evidence that all of this capability is needed, or should we test a prototype? |

There is no need to divide "value" by "points" to manufacture an objective score when both quantities are rough conventions with high uncertainty. **Numbers do not replace discussions about value.** For mandatory items that protect data or compliance, comparing "commercial value per point" can also lead to wrong decisions.

### 4.2. Estimation Helps Identify How to Split Work

An item with a very large estimate may actually bundle multiple needs:

> "Learners manage all learning progress, history, device sync, study reminders, and detailed reports."

Instead of debating "34 or 55 points?", the team can find vertical slices:

1. Learners **resume an in-progress lesson** on one device.
2. Learners view **basic progress** per course.
3. Learners **sync their position** across two devices.
4. Learners set **study reminders** for their preferred time.

Each slice needs enough UI, data, rules, testing, and quality to be usable/verifiable. "Build the database first, then the frontend" may be a sequence of technical tasks, but each part does not necessarily deliver independent user value.

### 4.3. Do Not Let "Easy" Replace "Valuable"

If a team always picks the items with the lowest points, they may neglect important improvements, severe technical debt, or security risks. Estimation supports **conscious prioritization decisions**, rather than acting as the sole prioritization criterion.

An item with high uncertainty may deserve early exploration to avoid spending months going in the wrong direction. In such cases, **small learning work** (interviews, prototypes, spikes) can be a better choice than either building a large feature or ignoring the problem.

## 5. Third Purpose: Supporting Planning with Real Capacity

### 5.1. Capacity Does Not Equal Theoretical Total Hours

Suppose a team has four people, each working eight hours a day for a five-day week. Nominal total hours are:

```text
4 people × 8 hours/day × 5 days = 160 hours/week
```

However, the team also handles operational support, customer communication, PR reviews, incident resolution, learning, leave, and technical coordination. **160 hours does not automatically equal 160 hours of new feature work.** Individual schedules, specialization, and dependencies can also prevent full parallelization.

When completion data from recent weeks is available, it usually reflects the system's reality better than multiplying total hours, provided the data remains applicable. When new work differs significantly from the past, extrapolate with caution.

### 5.2. A Plan Is a Set of Choices Under Constraints

A useful plan should explain:

- Which outcome goals have the highest priority?
- Which slices can realistically reach Done within current time and capacity?
- Which pieces of work cannot run in parallel due to dependencies?
- Which testing, operational, and security conditions cannot be dropped?
- What is the largest uncertainty, and when do we need to learn about it?
- If urgent work, leave, or scope changes arise, how will we adjust?
- When will the team update the forecast based on new data?

Estimation provides information **to choose scope and sequence**; it does not make every option feasible.

### 5.3. Progressive Planning

Three horizons can be used to vary the level of detail:

| Horizon | Question | Role of estimation |
| --- | --- | --- |
| **Later — further out** | Is this opportunity worth pursuing? Which uncertainties could change the decision? | Very rough estimation or none yet; prioritize identifying risks, value, and what needs to be learned. |
| **Next — upcoming** | Should this work enter the near-term selection? What are the dependencies and slices? | Compare relative size, clarify major issues; re-estimate after splitting if helpful. |
| **Now — ready to execute** | Can the team complete this safely in the current cadence? | Assess clearly enough to support item selection, coordination plans, and short-term forecasts. |

**Progressive planning** does not mean waiting until the last minute to look at risks. Partner API contracts, approvals, or data migrations with long lead times must be investigated early enough even if the feature is still in the Later horizon.

## 6. Fourth Purpose: Managing Uncertainty and Expectations

### 6.1. Why Is a Single Number Easily Misunderstood?

Suppose a team says "done in 10 days." No one knows whether that means:

- Ten person-days for one individual?
- Ten working days if no incidents occur?
- Ten calendar days from today including waiting for testing?
- A milestone with a high probability of success or just an optimistic scenario?
- Whether security checks, legacy data handling, and release are included?

A better answer:

> "With scope limited to supporting a single login provider, if the API and account rules are verified in the next two days, we expect to complete development and verification in about two to three working weeks. The biggest dependency is handling duplicate email accounts; after checking the API, we will update the forecast."

The timeframe above is merely an **illustrative example**, not a result calculated from real team data. It is useful because it clarifies conditions and when re-learning happens.

### 6.2. Using Ranges and Scenarios Properly

A team can present multiple scenarios based on assumptions:

| Scenario | Illustrative conditions | Projection |
| --- | --- | --- |
| **Favorable** | API is stable, data fits cleanly, no major interruptions | Complete in the shorter range |
| **Baseline** | Normal integration issues and review/testing time | Complete in the central range |
| **Plausible unfavorable** | Dependency is delayed, additional business edge cases discovered | Requires smaller scope, longer time, or a new decision |

Do not arbitrarily call a range a "90% probability" without an appropriate model, data, or evaluation supporting that percentage. You can state explicitly: **"these are scenarios, not a statistical confidence interval."** If historical simulation is used to derive probability percentiles, verify data quality and similarity to future work.

### 6.3. Risks Should Be Stated Explicitly, Not Hidden Inside a Score

A "13-point" story does not tell anyone where the risk lies. Notes can be used instead:

| Unknown | Potential consequence | How to reduce uncertainty |
| --- | --- | --- |
| Partner has not confirmed API contract | Integration delay, forced design change | Spike to verify contract and sandbox |
| Address-based fee calculation rules are ambiguous | Rewriting logic, incorrect checkout charges | Discuss concrete examples with domain and QA specialists |
| Legacy data is missing fields | Larger migration/conversion scope than expected | Sample legacy data, run a bounded conversion trial |
| Test pipeline is unstable | Hard to tell which changes are safe | Improve CI reliability before scaling frequent delivery |

After an unknown is resolved, **the estimate or forecast may change**. This is a rational update based on new information, not automatic proof that someone "estimated poorly."

## 7. Common Estimation Approaches: Choosing by the Question to Answer

No single method is always best. What matters is the **unit of measurement, the object being estimated, and the decision to support**.

### 7.1. Absolute Estimation in Person-Hours or Person-Days

Example: "approximately 12–18 person-hours are needed to implement and test this rule within the agreed scope."

**Useful when:** work is familiar, small, and has a clear implementation path; coordinating capacity across specializations or estimating cost.

**Limitations:** numbers are easily mistaken for calendar time; novel development carries high uncertainty, and waiting time can exceed active work time. Turning this into a forecast requires capacity and flow information.

### 7.2. Relative Estimation

The team selects a few benchmark items and compares new work by **relative size within the team's own context**. Options include:

- T-shirt sizes: **S / M / L / XL**.
- Point sequences, such as **1 / 2 / 3 / 5 / 8 / 13**.
- Tier groups: small / medium / large / needs further discovery.

**Useful when:** fostering dialogue about relative scale between items and splitting oversized work without forcing premature time precision.

**Limitations:** "5 points" has no universal meaning. Two teams with different architectures, Definitions of Done, skills, and splitting habits may assign different points; **never compare velocity or points across teams to rank performance**.

### 7.3. From Workflow Data to Forecasting

With sufficiently comparable work and a stable measurement system, a team can inspect:

- **Throughput:** number of items completed within a time period.
- **Cycle time:** time an item takes to traverse a defined section of the workflow.
- **WIP:** amount of work currently in progress simultaneously.
- **Work item age:** elapsed time an unfinished item has spent in the workflow.

These are empirical data points for forecasting future work, especially when the team regularly delivers items split at a relatively consistent granularity. Flow-based forecasting **does not assume every item is identical**; teams must check variance, work types, and process changes.

### 7.4. When Are Point Estimates Unnecessary?

Story points may not be needed when:

- Items are small and relatively uniform enough to manage as a flow.
- Throughput/cycle time data answers completion questions better.
- The cost of recurring estimation meetings outweighs the decision value they bring.
- The team can select work using priority, capacity, risk, and explicit policies without converting to points.
- Work is highly uncertain: investing in a **small learning experiment** is more useful than producing a falsely precise point number.

This does not mean "no estimates" is a mandatory Agile rule or that planning is unnecessary. The team must still **explain capacity, sequencing, risks, and forecasts** in a way that serves stakeholders.

## 8. From Estimation to Forecasting: A Conditional Quantitative Example

Suppose a product maintenance team has the following history of **weekly throughput**. All figures are **hypothetical data for learning purposes**.

| Recent week | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Items completed | 6 | 8 | 7 | 9 | 5 | 8 | 7 | 6 |

Total items completed is **56 over 8 weeks**, averaging **7 items/week**; the lowest observed value in the sample is **5**, and the highest is **9**.

The refined backlog has **21 remaining items** in the proposed scope. A very simple calculation:

```text
At the average rate: 21 / 7 = 3 weeks

If completing only 5 items/week: 21 / 5 = 4.2 → requires at least 5 full weeks

If completing 9 items/week: 21 / 9 ≈ 2.33 → requires at least 3 full weeks
```

Thus, under **assumed pace scenarios of 5–9 items/week**, the arithmetic result is roughly **3–5 full weeks**. This must not be interpreted as a guaranteed probability range. Why?

1. **The sample is only eight weeks:** it may not capture seasonal variation, major incidents, or holidays.
2. **Item sizes may differ:** if the upcoming 21 items are heavier than historical ones, throughput may drop.
3. **Dependencies and execution order exist:** many items cannot run in parallel or require external approval.
4. **Quality and release conditions:** "Done" must be defined consistently; if pre-user verification remains, it must be accounted for.
5. **Scope changes:** newly added or canceled items change the denominator/numerator.

If the team needs a quantified confidence level, they may consider **Monte Carlo simulation based on the historical data distribution** after verifying inputs and assumptions. Never invent "85% chance of finishing in four weeks" from the table above alone.

### 8.1. Using Estimate Points to Forecast: Conditions and Limits

Suppose a team chooses story points and completes **20, 24, 22, and 18 points** across four recent Sprints. The average in the team's frame of reference is **21 points/Sprint**.

If **63 points** remain, estimated under the same convention, raw division yields:

```text
63 points / 21 points per Sprint ≈ 3 Sprints
```

This is only a **preliminary scenario** if the team, Definition of Done, estimation style, work types, and capacity remain relatively stable. It does not turn story points into units of time, does not guarantee a finish date, and is meaningless when compared against another team's velocity.

If the Product Owner adds new items, Developers re-split PBIs, or a team member is pulled into prolonged incident support, the data must be revisited. A useful forecast is **continuously updated based on actual completion progress**.

## 9. What Should a Forecast Conversation Include?

Instead of merely presenting "ETA = 3 weeks," a brief forecast summary can include:

| Component | Example |
| --- | --- |
| **Decision question** | Can we include the resume-lesson feature in the next release? |
| **Target outcome** | Learners return directly to their unfinished position to reduce time spent searching for lessons |
| **Scope under consideration** | Save position and resume on a single device; cross-device sync is a later option |
| **Input data/estimates** | Historical throughput, item sizes, verified integration cases |
| **Assumptions** | Progress-saving API is stable; team retains expected capacity for development and testing |
| **Conditional forecast** | Range or scenarios, explicitly noted as not a date commitment |
| **Major risks** | Login session sync; legacy progress data; offline devices |
| **Options if forecast shifts** | Narrow scope first; run data spike; adjust timing with stakeholders |
| **Next update point** | After integration spike or after each throughput observation cadence |

What matters is that stakeholders understand **what decision they need to make**. If they need to decide whether to schedule a marketing campaign on a fixed date, a single average is insufficient; the team must discuss risks, scope options, and reassessment checkpoints.

## 10. Estimation in Scrum: Supporting Empiricism and Sprint Selection

### 10.1. What Does the Scrum Guide Say About Item Sizing?

According to the *Scrum Guide 2020*:

- The **Product Backlog** is an emergent, ordered list of what is needed to improve the product.
- **Product Backlog refinement** is the ongoing act of breaking down and further defining Product Backlog Items (PBIs), which may include adding description, order, and size.
- **Developers are responsible for sizing PBIs**; the Product Owner may influence them by helping the team understand items and trade-offs.
- During **Sprint Planning**, Developers select PBIs through discussion with the Scrum Team about goals and what can be done, considering past performance, upcoming capacity, and the Definition of Done.

The Scrum Guide **does not mandate story points, Planning Poker, the Fibonacci sequence, or velocity**. A team may use other methods for communication and forecasting.

### 10.2. Connecting Estimation to the Sprint Goal

The Sprint Goal is the commitment for the **Sprint Backlog** per the Scrum Guide, giving the team a shared objective and flexibility in how to achieve it as new insights emerge. Estimation should not be used to turn the entire selected set of PBIs into a rigid promise that cannot be adjusted under any circumstances.

For example, suppose the Sprint Goal is:

> "Learners can return to the exact unfinished spot in a course on a single device."

The team can select PBIs supporting this outcome and clarify the rest. If during the Sprint they discover multi-device sync poses a major risk, the team can defer the sync part not essential to the core goal, uphold the Definition of Done, and negotiate plan adjustments with the Product Owner.

### 10.3. Estimation Outcomes Must Improve Conversation

When two Developers assess a PBI differently, the group should check:

- Do we understand the same behavior and acceptance criteria?
- Are integration testing, legacy data, and access-control risks included?
- Is part of this actually a separate requirement that should be split out?
- Does this work belong to the Sprint Goal, or should it stay in the backlog?

If the Product Owner asks "change 13 points down to 5 so it fits the Sprint," **a lower number does not make the actual workload smaller**. Adjust scope, reduce uncertainty, or change selection through transparent conversation.

## 11. Estimation and Forecasting in Kanban: Observing Workflow

The Kanban Method emphasizes visualization, limiting WIP, managing flow, making policies explicit, establishing feedback loops, and improving collaboratively. For a continuous-flow system, **forecasting from empirical data** can be more suitable than scoring every ticket.

### 11.1. The Question "When Will This Item Be Done?"

A team can examine the **cycle time of similar completed items** to understand variation. If flow is stable and measurement points are consistent, historical cycle time percentiles can support cautious forecasts.

Example: "Under our current item definition and similar work types, most past items completed within X–Y time." This statement should include the **observation period, distribution, and system conditions**. If incidents occur, new work is fundamentally different, or WIP grows out of control, historical data is no longer sufficiently representative.

### 11.2. Service Level Expectation (SLE) and Proper Interpretation

In the *Kanban Guide*, a **Service Level Expectation (SLE)** forecasts how long an item should take to flow from start to completion, typically based on historical data and often expressed as a duration with an associated probability.

An SLE **is not an absolute guarantee** that every item finishes by the same deadline. When a system lacks sufficient data, the team can start with an agreed expectation, then validate and refine it with data. Pay attention to the specific guide and terminology adopted by the organization, as the "Kanban Method" and various guides have differing scopes and versions.

### 11.3. WIP and Work Item Age Reveal Risks Before It Is Too Late

The longer an item sits in the workflow, the sooner the team should inspect what it is waiting on and whether it is blocked. A rosy time forecast paired with continuously rising WIP can signal an unstable system.

```mermaid
flowchart TD
    A["New item requiring a decision"] --> B{"What needs to be forecast?"}
    B -->|"Size or risk of the work"| C["Discuss assumptions, compare relatively, split work"]
    B -->|"Completion time"| D["Observe throughput, cycle time, capacity"]
    C --> E["Clarify scope and quality conditions"]
    D --> E
    E --> F["Provide scenarios or a conditional forecast"]
    F --> G["Execute, inspect, deliver, and gather feedback"]
    G --> H["Update data and forecast"]
    H --> A
```

Key takeaway: **the earlier workflow shifts are detected, the greater the chance to adjust plans before everyone waits until the deadline only to discover the risk**.

## 12. How Do XP and Technical Quality Affect Estimation?

**Extreme Programming (XP)** emphasizes practices such as test-first/TDD, continuous integration (CI), refactoring, pair programming, simple design, and small releases. These practices do not make the future certain, but they help:

- Verify small changes faster and reduce regression defects.
- Detect integration risks early, reducing late-cycle surprises.
- Break work down, improving comprehension and design adaptability.
- Keep software in a state capable of delivering value early.
- Generate more reliable workflow data through relatively steady delivery increments.

**Never lower an estimate by skipping testing or compromising quality.** If a team "projects" completion on day three only because integration and verification were omitted, that is an incomplete scope estimate.

A system with high technical debt, a frequently red pipeline, or lengthy manual testing will exhibit different variance than a stable team. Forecasts must reflect **the actual existing system**, not ideal capacity as the default.

## 13. Running Case Study: Forecasting the "Resume In-Progress Lesson" Feature

Suppose an e-learning platform team notices learners must manually search for their lesson when returning to a course. The Product Owner wants to improve the experience in the upcoming release, while a marketing campaign is scheduled to launch in six weeks.

### 13.1. Step 1 — Clarify the Problem and Decision to Support

**Expected value:** learners return to the exact spot where they stopped, reducing time spent searching for lessons and increasing course completion likelihood.

**Planning question:** "Can we deliver a sufficiently valuable and safe slice before the campaign? Which parts are essential, and which can wait?"

The team avoids a vague answer like "this feature is 20 points" before identifying **slices**.

### 13.2. Step 2 — Discuss and Split Scope

| Slice | Verifiable value | Uncertainty / risk |
| --- | --- | --- |
| **A — Save and resume on one device** | Learner returns to the saved lesson and position | Save-timing rules, course access permissions |
| **B — Multi-device sync** | Study on phone, then resume on desktop | Progress conflicts when devices update concurrently |
| **C — Offline support** | No lost progress during network drops | Re-sync, stale data, conflict resolution |
| **D — Personalized study reminders** | Learners return at suitable times | Usefulness, notification permissions |

With a six-week schedule constraint, the team can treat **A as the first release candidate**, while B/C/D require additional evidence or capacity. Essential requirements such as authorization, progress correctness, and testing remain part of A.

### 13.3. Step 3 — Estimate to Uncover Unknowns

During refinement:

> **Developer A:** "A is fairly small if the database already stores position."
>
> **Developer B:** "I don't know what happens when a learner completes a lesson while the system still holds a previous saved position."
>
> **Tester:** "We need to verify learners who lose course access cannot use a saved position to open locked content."
>
> **Product Owner:** "The initial goal is for learners to resume the most recent lesson accurately. Multi-device sync can be prioritized later if demand is clear."

The main result is not the final point count. The team has:

- Agreed on a valuable slice.
- Clarified lesson-completion rules and access permissions.
- Separated multi-device sync risks from the first delivery.
- Established a basis for technical choices, testing, and feedback timing.

### 13.4. Step 4 — Forecast and State Options

Suppose the team has relatively stable completion-time data for similar items. They lay out scenarios for slice A with explicit assumptions. Illustrative example:

| Option | Condition | Actionable decision |
| --- | --- | --- |
| **A is small enough and existing data API fits** | Can develop, test, and release within projected window | Select A to validate outcomes; keep B/C/D in the backlog |
| **Legacy progress data proves unreliable** | Needs data inspection/migration or narrowed target user set | Prioritize spike, apply controlled scope reduction, update forecast |
| **Authorization risk remains unresolved** | Slice fails safety standards | Delay release or choose another approach; never cut authorization checks just to hit the date |
| **Feedback shows users need multi-device sync more than single-device resume** | Value hypothesis shifts | Revisit priorities and campaign plan instead of blindly completing the old plan |

If campaign decisions are needed, the team must state **when progress will be reassessed and who adjusts scope or campaign messaging**.

### 13.5. Step 5 — Deliver and Update the Forecast

After a few small changes, the team observes real data: completion pace, defects, blockers, and learner feedback. With results in hand, they update remaining work and release plans. If A succeeds technically yet learners still drop off due to confusing navigation, the team should reorder the backlog to solve the real problem rather than assuming B must be built immediately.

**This is the true role of estimation in Agile:** supporting initial choices, then being **tested and replaced by new knowledge** as the team delivers incrementally.

## 14. Mistakes That Destroy the Value of Estimation

| Common pitfall | Harm caused | Corrective direction |
| --- | --- | --- |
| **Treating estimates as immutable promises** | Hides uncertainty, creates pressure to falsify reports | Distinguish estimate, forecast, target, commitment, and update when assumptions change |
| **Forcing points down to fit a plan** | Does not change actual scope or risk; corrupts data | Discuss splitting, scope changes, or capacity before finalizing plans |
| **Comparing velocity across teams** | Points are internal conventions; incentivizes artificial inflation | Compare outcomes by value, quality, and each system's own trends |
| **Using points or hours to evaluate individuals** | Causes people to hide difficulties, avoid hard work, and reduce collaboration | Measure to improve the system, not score people |
| **Estimating hundreds of distant backlog items in detail** | Wastes effort when priorities and needs change | Clarify progressively based on timing and risk |
| **Omitting testing, review, and operations** | Overly optimistic plans and defects piling up at the end | Include Definition of Done and quality policies in assessments |
| **Using only historical averages** | Masks distribution, blocked items, and worst-case scenarios | Inspect variance, blocked work, risks, and scenarios |
| **Lumping all uncertainty into one big number** | No clarity on what actions reduce risk | Explicitly record assumptions, dependencies, verification items, and owners |
| **Holding repeated meetings to agree on one point value** | Discussion cost exceeds decision benefit | Stop once enough is known to decide; split or spike when disagreement is large |
| **Believing "no estimates" means "no forecasting"** | Stakeholders lack a basis for decisions | Use capacity and empirical flow data where appropriate |
| **Equating higher throughput with higher value** | May simply reflect splitting items smaller | Combine user outcomes, quality, and workflow metrics |
| **Releasing on time despite failing quality** | Increases defects, technical debt, and user data risk | Keep quality guardrails and adjust scope or timing |

A critical warning sign: **in meetings, people argue over "the exact point number" longer than "what problem we are solving and where the risks lie."** When that happens, return to the decision question the estimate is meant to support.

## 15. How to Run a Short, Useful Estimation Conversation

The following sequence can be used for a PBI likely to be selected soon:

1. **Restate the desired outcome.** Who benefits and what evidence of need exists? Which Product Goal or flow objective does this serve?
2. **Clarify boundaries.** What behaviors are in scope vs. out of scope? What are the acceptance criteria, error cases, and core quality requirements?
3. **Surface differences in understanding.** Each person shares risks, assumptions, or approaches, especially viewpoints differing from the majority.
4. **Choose a fitting estimate format.** Relative size, effort range, or simply checking feasibility? Is reliable throughput data available?
5. **Discuss divergence instead of bargaining numbers.** If assessments differ sharply, identify the root cause and split or spike when needed.
6. **Record conditional results.** Note key assumptions, dependencies, uncertainty level, and open questions.
7. **Connect to a decision.** Can the team now order the item, pull it into a Sprint/flow, adjust scope, or run discovery?
8. **Set an update trigger.** When new information arrives, work completes, or priorities shift, who will revisit the estimate/forecast?

Do not turn all eight steps into a mandatory ritual for every request. A small bug with clear reproduction steps can be assessed quickly; a payment change with partner dependencies needs deeper clarification.

### 15.1. Minimal Recording Template

```text
Item: Learner resumes an in-progress lesson
Goal: Reduce time spent finding the lesson when returning to a course
Initial scope: Save position and resume on a single device
Excluded: Offline and multi-device sync
Mandatory quality: No access to revoked content; accurate progress data
Estimate or forecast basis: [unit/data source chosen by team]
Key assumption: Existing progress-saving system can be reused
Risks / open questions: Handling completed lessons and legacy progress records
Clarification needed: Verify API and sample data with owner
Update checkpoint: After API verification and a working slice
```

This template intentionally **leaves out point counts or guessed dates**. The team adds them only when a decision requires them and an appropriate basis exists.

## 16. Evaluating the Quality of Estimation Practices

"Good estimation" does not mean every item finishes on the exact predicted point or date. Observe **whether conversations and decisions improved**:

| Signal | Possible meaning | What to watch out for |
| --- | --- | --- |
| Major risks are discovered before starting | Estimation helped clarify shared understanding | Do not just count risks; ensure they are addressed |
| Large items are split into valuable slices | Easier incremental delivery and feedback | Avoid splitting purely along technical layers |
| Less waiting due to missing business decisions | Refinement and collaboration improved | Look at system causes, not individual blame |
| Forecasts update with real data | Plans reflect new learning | Do not punish honest updates when news is unfavorable |
| Variance is explained and managed | Team understands impact of dependencies, capacity, and work types | Do not try to eliminate all change, since adaptation creates variance |
| Delivery quality remains stable | Estimates include completion standards | Rising speed with rising bugs and incidents is a warning sign |
| Stakeholders make clearer scope decisions | Numbers served real trade-offs | More precise points do not automatically yield better decisions |
| User outcomes are observed | Selected work benefits the product | Do not equate "accurate forecast" with "right user need" |

In retrospectives, the team can ask: "What did we learn through estimation this cycle?", "Which assumption caused the biggest discrepancy?", "Should we adjust work splitting, WIP policies, testing, or stakeholder communication?" The goal is to **improve forecasting quality through learning**, not hunt for whoever got a number wrong.

## 17. Practice Exercises

### Exercise 1 — Identify the Decision Question

The Product Owner asks, "How long will offline learning take?" Propose **five questions** to clarify the user, value, scope, quality conditions, and dependencies before offering an estimate. Then write a response expressing **assumptions and an uncertainty range**, avoiding false certainty.

### Exercise 2 — Separate Effort and Calendar Time

A task requires 3 person-days of development, 2 person-days of testing, 4 days waiting for partner data, and up to 2 days waiting for review. Why can we not conclude the work will finish in 5 calendar days? Describe a few ways the work might move through the flow and what assumptions must be verified before scheduling.

### Exercise 3 — Choose an Estimation Tool

Consider three contexts:

1. A product team has steadily delivered similar item types for a year.
2. A team begins integrating a technology none of them has used before.
3. A team has a diverse backlog and spends extensive refinement time arguing over points.

Which approach would you consider: relative estimation, an uncertainty-reducing spike, throughput/cycle time forecasting, or dropping point scoring? Explain the **decision to support** and data required.

### Exercise 4 — Read Throughput Data

Given eight illustrative weeks with **6, 8, 7, 9, 5, 8, 7, 6** items/week and 21 remaining items:

1. Calculate average throughput.
2. State week scenarios at paces of 5, 7, and 9 items/week.
3. Why can this range not be called **"90% certain"**?
4. Name four conditions that would require updating the forecast.

### Exercise 5 — Dialogue Around Divergent Estimates

A story is estimated at 3, 5, and 13 points. Write a short dialogue where the team uncovers at least **two different assumptions**. Propose a clarification step or smaller slice instead of simply taking the average.

### Exercise 6 — Release Date Constraint

A marketing campaign starts in four weeks, while the team has one large feature item, one mandatory security item, and two small UX improvements. Show how to discuss **goals, trimmable scope, non-negotiable conditions, risks, and contingency options**. Why does lowering estimate points fail to solve the schedule constraint?

## 18. Key Takeaways

**Estimation in Agile is a vehicle for shared understanding, surfacing assumptions, comparing options, and making grounded plans.** A number is useful only when listeners know **what it measures, what assumptions accompany it, and what decision changes because of it**.

Estimates **differ from forecasts**, and forecasts **differ from targets, deadlines, or commitments**. Teams may use story points, T-shirt sizes, person-days, or throughput/cycle time data depending on context; no single unit is mandatory for every team. Scrum encourages clarifying PBIs and delivering quality Increments, Kanban supports forecasting from workflow data, and XP practices reduce technical risk and improve the ability to deliver change.

When items are split small, delivered safely, and evaluated against results, teams gain better information to **update forecasts and backlog priorities**. That is how estimation serves adaptive software development: **honest conversation → sound choices → incremental delivery → empirical learning → plan adjustment**.

## References

1. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — values of collaboration, responding to change, delivering working software, and adaptation.
2. [The Scrum Guide](https://scrumguides.org/scrum-guide.html), November 2020 edition — Product Backlog refinement, Developers sizing PBIs, Sprint Planning, Sprint Goal, and Definition of Done.
3. Mike Cohn, *Agile Estimating and Planning* (2005) — relative estimation, adaptive planning, and communicating uncertainty.
4. Mike Cohn, *User Stories Applied: For Agile Software Development* (2004) — discussing user stories and clarifying item scope.
5. [Kanban University — The Official Guide to the Kanban Method](https://kanban.university/kanban-guide/) — managing workflow, limiting WIP, and improving through feedback.
6. [Kanban Guide](https://kanbanguides.org/english/) — flow metrics, SLE, and flow-data forecasting.
7. Daniel S. Vacanti, *Actionable Agile Metrics for Predictability: An Introduction* (2015) — using cycle time, throughput, WIP, and empirical data-based forecasting.
8. [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — technical development practices for fast feedback and safe change delivery.
