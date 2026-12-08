# Expressing Completion Likelihood with Ranges and Probabilistic Forecasts

A team is building a "Resume Learning" feature for an e-learning platform. Stakeholders ask: "When will the feature be done?" If the answer is merely "next Friday," listeners easily hear a firm promise, even though the team still has to handle cross-device progress sync and does not know how many integration bugs will surface. Conversely, answering "impossible to tell" fails to help the Product Owner decide on scope, risk tolerance, or launch timing.

**Probabilistic forecasting** offers a more helpful way to communicate: "Given current scope and conditions, the team's model estimates roughly an 85% likelihood of completing by the end of week four; to reach around 95% confidence, we should plan up to week five." That answer **does not guarantee an outcome**, yet clarifies uncertainty and enables responsible decision-making.

This lesson belongs to the **Estimation and Forecasting** chapter of the **AGILE_DEVELOPMENT** module. Agile's spirit is delivering incremental value, gathering early feedback, and adapting to new learning. Forecasting should therefore support Product Backlog management, Scrum planning, Kanban flow measurement, XP technical feedback, and continuous improvement—rather than merely producing a tidy-looking end date.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **estimation**, **probabilistic forecasting**, **commitment**, and **business targets**.
2. Express forecasts using **probability of completion before a milestone**, **percentile milestones**, or **time ranges paired with probabilities**.
3. Understand how throughput, cycle time, WIP, remaining workload, and variability affect forecasts.
4. Explain the principles of Monte Carlo simulation and read a forecast summary table on your own.
5. Avoid confusing a **prediction interval** with a **statistical parameter confidence interval** or a risk-free guarantee.
6. Update forecasts when scope, capacity, quality, and evidence shift; recognize when not to trust a model.
7. Present forecasts to the Product Owner and stakeholders in ways that support decisions on scope, timing, risk, and product value.

## 2. Estimation, Forecasting, and Commitment Are Three Distinct Things

| Concept | Core question | Example | Pitfall |
| --- | --- | --- | --- |
| **Estimate** | How much effort, time, or complexity might this work take? | "The progress-sync story carries more uncertainty than the display-button story." | Treating an estimated number as a known fact |
| **Forecast** | Given current data and assumptions, when or with what probability will an outcome occur? | "There is roughly an 80% chance of finishing the 12 remaining items in 5–7 weeks, depending on actual distribution." | Giving a single date without conditions or uncertainty |
| **Target** | By when does the organization want to achieve an outcome? | "We need to pilot with learners before the enrollment campaign." | Substituting a desired date for capacity evidence |
| **Commitment** | What will we take responsibility for executing or upholding within agreed boundaries? | "The team commits to transparent progress, protecting the Definition of Done, and raising forecast shifts early." | Turning an 80% forecast into a 100% guarantee |

Estimates can serve as **inputs** to forecasts, yet not every forecast requires estimating each story. For instance, when a team has a history of completing many items of fairly consistent size, they can use **actual throughput** to forecast item counts without summing story points.

Commitments do not vanish in Agile either: teams remain accountable for quality, transparency, and agreed obligations. However, **committing to how risks are managed** differs from **asserting a certain completion date** before strong evidence exists.

### A Good Answer Usually Has Four Parts

> "For the **12 backlog items defined at forecast time**, based on **the team's recent workflow data**, we estimate an **80% likelihood of completing before milestone X**. The forecast will shift if **scope grows, dependencies stretch, or team capacity changes**. We will review weekly or upon major events."

The 80% figure in this example only illustrates phrasing, not a calculation from a specific project.

## 3. Expressing Completion Likelihood with Probability

Suppose we define:

- **T**: number of weeks needed to finish the entire scope under review, counted from forecast time.
- **d**: a number of weeks or a deadline of interest.
- **p**: a desired probability threshold, such as 0.50, 0.85, or 0.95.

Then:

\[
P(T \le d)
\]

is the **model-projected probability that work finishes no later than milestone d**, assuming model assumptions match reality. This is usually the clearest way to answer: "If we must finish by this date, what are our odds?"

### Three Primary Ways to Present Results

| Presentation format | Question | How to read it |
| --- | --- | --- |
| **Probability by deadline** | "What is the chance of finishing by the end of week four?" | "The model yields a 90% probability of finishing no later than week 4." |
| **Time milestone by percentile** | "When do we reach 85% confidence?" | "The P85 mark is end of week 4: roughly 85% of scenarios finish on or before then." |
| **Time range with probability** | "What is the chance completion falls within weeks 3–5?" | "x% of scenarios finish within that interval under the chosen model." |

The **85th percentile (P85)** is the time milestone at which cumulative completion probability **on or before** that date reaches at least roughly 85%. P85 does **not** mean 85% of features are built, nor does it mean the team is guaranteed to finish after that milestone.

### Percentiles and Work Duration Are Two Different Axes

A forecast might say: "P50 at week 3, P85 at week 4, P95 at week 5." This means:

- At least roughly 50% likelihood of finishing on or before week 3.
- At least roughly 85% likelihood of finishing on or before week 4.
- At least roughly 95% likelihood of finishing on or before week 5.

**These values mark points along a single time distribution**, not three separate execution schedules. Higher desired confidence typically requires allowing more time.

## 4. Before Computing Probabilities, Define What "Done" Means

If parties use "done" to mean different things, even the sharpest forecast model will mislead.

| Completion milestone | What is actually verified | Example |
| --- | --- | --- |
| **Technical task Done** | One technical piece meets internal criteria | Progress-saving API tested |
| **User story meets Done** | A complete user/business behavior meets the Definition of Done | Authorized learner reopens exact active lesson |
| **Increment ready to use** | Integrated product slice meets standards needed for use | "Resume Learning" flow works safely within stated scope |
| **Released** | Increment reaches a specified environment or user cohort | Feature enabled for 10% of eligible learners |
| **Outcome achieved** | Users actually benefit under an agreed metric | Learners find the right lesson faster during observation window |

A backlog showing 15 items marked Done **does not prove** the feature is released or delivering the desired outcome. When forecasting a "release date," include real release activities and conditions; when forecasting "7-day learner retention target," include the required **observation window**.

### Record Five Boundaries

1. **Scope:** how many stories, items, or behaviors must finish; are bug fixes, migrations, and required docs included?
2. **Start point:** measured from today, Sprint start, or when an item enters Doing?
3. **End point:** Done, approved, released, or outcome-verified?
4. **Unit:** working days, calendar weeks, Sprints, or item count; keep conversions consistent.
5. **Quality conditions:** which standards cannot be lowered just to hit a date—such as authorization and data integrity.

Unclear scope is one of the top reasons forecasts create **false precision**. Keep "12 clarified items" separate from "a pool of undiscovered requirements."

## 5. What Data Is Useful for Forecasting?

Common data sources in Agile development:

| Data | Practical definition | Useful for | Watch out for |
| --- | --- | --- | --- |
| **Throughput** | Items completed per time interval under a consistent Done boundary | Forecasting items completable per week/day | If item sizes, types, or splitting shift sharply, history loses representativeness |
| **Cycle time** | Time from starting work to Done per item | Forecasting single-item duration, variance, and bottlenecks | Does not automatically equal completion time of a multi-item parallel backlog |
| **Lead time** | Time from request intake to defined delivery/Done milestone | Forecasting requester wait time | Start/end milestones must align |
| **WIP** | Started items not yet finished | Understanding flow, overload risk, and waits | High WIP alone does not give a finish date without throughput |
| **Work item age** | Time an active item has been underway without reaching Done | Spotting stalling items and prioritizing unblocking | Never confuse with completed-item cycle time |
| **Velocity / story points** | Total estimated points of items meeting Done per one team's convention | Relative planning within the same team when consistent | Points are not hours, not standardized across teams, and do not measure user value |
| **Remaining scope** | Count/units of work needing to reach chosen end milestone | Direct input for completion-time forecasts | Backlog may grow or resize |
| **Available capacity** | Changes in staffing, leave, on-call rotation, dependencies | Adjusting model assumptions | Full-team history rarely applies unchanged during heavy absences |

### Good Data Needs Context

Before using historical figures, ask:

- Were completed items verified as **meeting the Definition of Done**, or just ticket-closed?
- Is work fairly homogeneous, or classified by type such as bugs, small stories, and integrations?
- Were there weeks with **0** throughput? Were those kept in the dataset? Dropping tough weeks biases forecasts optimistic.
- Did long holidays, team turnover, pipeline changes, architecture shifts, or altered splitting habits make old history non-representative?
- Are active WIP, external dependencies, or quality bugs missing from remaining scope?
- Is data measured in **working days** or **calendar days**, accounting for holidays and incidents?

There is no universal "N weeks of data needed" rule. Smaller, noisier datasets carry higher uncertainty; state limits clearly and avoid overconfident percentile claims.

## 6. Forecasting Approaches and When to Use Them

| Approach | How it works | When useful | Limitations |
| --- | --- | --- | --- |
| **Expert range estimation** | Ask implementers for favorable, typical, and unfavorable scenarios plus conditions | Novel work lacking relevant history; early risk conversations | Vulnerable to optimism bias, anchoring on target dates, or management pressure |
| **Average-pace forecast** | Divide remaining volume by appropriate average throughput or velocity | Very fast preliminary sizing | Averages hide variance and yield no probabilities |
| **Empirical cycle time / SLE** | Inspect completion duration distribution of similar items | Single-item forecasts or service expectations | Never treat a single-item percentile as the completion percentile of a multi-item project |
| **Monte Carlo from throughput history** | Simulate many completion paths by sampling historical periods | Forecasting periods needed to finish a batch of items | Depends on representativeness, sampling model, and scope control |
| **Explicit-variable model** | Combines phases, capacity, holidays, risks, and dependencies | Structured work or major capacity shifts | More assumptions require stricter validation and explanation |

A simple yet **transparent, appropriately grounded model** beats a complex black box nobody can explain. With just a few wildly different items, simulating historical throughput produces pretty numbers on shaky footing.

## 7. Probability Calculation Example from a Small Model

To grasp the math, we use an intentionally simple model and **compute exact probabilities**, before needing computer simulation.

**Hypothetical scenario:** A team has **3 small, similarly sized stories left**, and each week can complete:

| Stories Done per week | Assumed probability |
| ---: | ---: |
| 0 | 20% |
| 1 | 50% |
| 2 | 30% |

Assume weeks follow this distribution **independently**, story count does not grow, nothing is counted Done before meeting standards, and stories fit within weekly intervals as modeled. These are **pedagogical assumptions**, not a literal law of every team.

Let **X₁, X₂, ...** be weekly throughput. Total stories finished after n weeks is:

\[
S_n = X_1 + X_2 + \cdots + X_n
\]

The team finishes the scope within n weeks if total Done stories is **at least 3**:

\[
P(T\le n)=P(S_n\ge 3)
\]

### 7.1. Probability of Finishing Within Two Weeks

Across two weeks, reaching at least 3 stories requires one of three pairs:

| Week 1 | Week 2 | Pair probability |
| ---: | ---: | ---: |
| 1 | 2 | 0.50 × 0.30 = 0.15 |
| 2 | 1 | 0.30 × 0.50 = 0.15 |
| 2 | 2 | 0.30 × 0.30 = 0.09 |

Summing the three cases:

\[
P(T\le2)=0.15+0.15+0.09=0.39=39\%
\]

Phrasing: **Under this illustrative model, the likelihood of completing all three stories no later than the end of week two is 39%.**

Never say "two weeks is definitely enough," nor "the team only finishes 39% of the work in two weeks." 39% is the **probability of the event of completing the entire scope**.

### 7.2. Probability of Finishing Within Three Weeks

A compact approach subtracts the probability of finishing **at most 2 stories** after three weeks from 1:

- Total 0 stories: all three weeks hit 0 → probability 0.2³ = **0.008**.
- Total 1 story: one week hits 1, two weeks hit 0 → probability 3 × 0.5 × 0.2² = **0.060**.
- Total 2 stories: either one week hits 2 and two hit 0, or two weeks hit 1 and one hits 0 → probability **0.036 + 0.150 = 0.186**.

Thus:

\[
P(T\le3)=1-(0.008+0.060+0.186)
=0.746=74.6\%
\]

### 7.3. Probabilities Across Multiple Milestones

Continuing with the same distribution gives:

| Deadline | Probability of ≥ 3 stories on or before milestone | Phrasing |
| --- | ---: | --- |
| End of week 1 | 0% | In the model, one week caps at 2 stories |
| End of week 2 | **39.00%** | Roughly 39% chance of finishing within two weeks |
| End of week 3 | **74.60%** | Roughly 74.6% chance of finishing within three weeks |
| End of week 4 | **91.28%** | Roughly 91.3% chance of finishing within four weeks |
| End of week 5 | **97.33%** | Roughly 97.3% chance of finishing within five weeks |

Weeks 4 and 5 can be verified by finding the probability of fewer than 3 stories and subtracting from 1. The table is a **mathematical consequence of assumed distributions**, not proof a real team hits those exact figures.

### 7.4. Reading Percentiles from the Table

- **P50:** week 3, since end of week 2 is 39%, whereas end of week 3 reaches 74.6%.
- **P85:** week 4, since end of week 3 falls short of 85%, while end of week 4 exceeds 85%.
- **P95:** week 5, since week 4 is 91.28%, while week 5 exceeds 95%.

In discrete weekly distributions, the P85 milestone at week 4 carries **91.28%** cumulative probability rather than exact 85%; it is the first integer milestone reaching at least 85%.

### 7.5. "Within a Range" Differs from "By a Milestone"

To express the probability of finishing **between week 3 and the end of week 5**, subtract the probability of already finishing before week 3 (i.e., on or before week 2) from the probability of finishing on or before week 5:

\[
P(3\le T\le5)=P(T\le5)-P(T\le2)
=0.97328-0.39=0.58328
\]

So there is **roughly a 58.3%** chance completion falls **in week 3, 4, or 5**. That differs from "97.3% chance of finishing **no later than** week 5." When communicating interval forecasts, always clarify **whether earlier completions before the interval start are included**.

## 8. Percentile and Range Forecasts: How to State Them Correctly

Percentiles let decision-makers choose their risk appetite:

| Milestone | Phrasing | Consideration in example |
| --- | --- | --- |
| **P50 = 3 weeks** | At least 50% chance of finishing no later than week 3 | Useful central discussion mark, yet carries substantial late risk |
| **P85 = 4 weeks** | At least 85% chance of finishing no later than week 4 | Suitable if organization tolerates moderate remaining risk |
| **P95 = 5 weeks** | At least 95% chance of finishing no later than week 5 | Leaves more buffer when lateness is costly |

There is no rule forcing every team to pick P85 or P95. Match risk tolerance to real consequences: a feedback pilot allows more flexibility than a partner obligation, while security and safety remain non-negotiable.

### When Presenting a Time Range

Two ways to state it clearly:

1. **Milestone range between two percentiles:** "The P50–P95 window spans weeks 3 to 5." This is a **range between two percentile marks**, not automatically an interval holding 95% of all outcomes.
2. **Forecast interval with probability:** "In our model, the probability of finishing between week 3 and end of week 5 is roughly 58.3%." This measures probability **landing inside** that specific window, excluding completions prior to week 3.

If you mean "probability of finishing **on or before** week 5 is 97.3%," say it directly instead of writing vaguely "the project lands in weeks 3–5 with 97.3% confidence."

### Distinguish Prediction Intervals from Confidence Intervals

- A **prediction interval / predictive range** describes **future outcomes** under a specific model and assumptions.
- A **confidence interval** in frequentist statistics describes **uncertainty when estimating a parameter** via a procedure with repeated-sampling coverage properties; it does not mean "x% chance the project lands in this interval."
- A **credible interval** in Bayesian inference carries probability over an unknown quantity given a model and prior; it still differs from future outcome predictions unless future outcome variation is modeled.

In product communication, prefer plain concrete phrasing: **"Under the current model, roughly x% of simulated runs finished before milestone d,"** paired with conditions and limits. Never label any pair of dates a "90% confidence interval" without valid statistical grounding.

## 9. Monte Carlo: From Throughput History to Completion Distributions

Section 7 used a tiny known distribution. Real backlogs hold many items, weekly throughput varies, and thousands of combinations exist, so teams often use **Monte Carlo simulation** to generate remaining-period distributions.

### 9.1. Core Idea

Suppose a team:

- Has **18 remaining backlog items** within a defined scope.
- Has recent weekly throughput history, e.g.: **[2, 3, 4, 1, 5, 3, 2, 4, 0, 3]** items/week.
- Provisionally assumes these weeks represent the upcoming period, while checking comparability of work types, staffing, and Done rules.

One simulation trial starts at 18 items, **randomly draws one throughput value** from history per week, subtracts completed items, and stops at zero remaining. Repeating thousands of times yields a completion-week distribution, from which we read:

- What percentage of trials finish **on or before week 5**?
- What is the earliest week reaching **at least 85%** of simulated completions?
- Does the model show a worrying **long tail** caused by consecutive low-throughput weeks?

### 9.2. Illustrative Pseudocode

~~~text
remaining_items = 18
historical_weekly_throughput = [2, 3, 4, 1, 5, 3, 2, 4, 0, 3]
simulations = 10000
max_weeks = 52
finish_weeks = []
unfinished_at_limit = 0

repeat simulations times:
    remaining = remaining_items
    weeks = 0

    while remaining > 0 and weeks < max_weeks:
        completed = random_choice(historical_weekly_throughput)
        remaining = max(0, remaining - completed)
        weeks = weeks + 1

    if remaining == 0:
        finish_weeks.append(weeks)
    else:
        unfinished_at_limit = unfinished_at_limit + 1

for each candidate deadline d:
    probability_by_d =
        count(finish_weeks where weeks <= d) / simulations

report:
    probability_by_deadline
    observed_percentiles
    unfinished_at_limit / simulations
    assumptions_and_data_quality
~~~

This is **pseudocode explaining the algorithm**, not a full statistical tool or an executed run. If any trials fail to finish within the cap, never drop them from the denominator and pretend 100% finished. Always report the simulation cap and unfinished rate.

### 9.3. Crucial Assumptions

Independent weekly sampling from history implicitly assumes:

1. **Backlog item splitting and Definition of Done remain fairly consistent**.
2. **Past throughput represents the future** across the forecast window.
3. Periods can be **sampled as chosen** without missing seasonality, holidays, batching, or backlog aging effects.
4. Remaining scope **does not grow**, unless scope growth is explicitly modeled.
5. Integration risks, rework, defects, or dependencies are already reflected in history or modeled separately.

If capacity shifts sharply or upcoming work differs radically from history, direct resampling can be **badly wrong**. Segment data, run capacity scenarios, combine expert judgment, or state plainly that reliable probabilities cannot yet be assigned.

### 9.4. Simulation Count Cannot Fix Bad Data

Running 100,000 trials on history missing 0-throughput weeks still yields biased outputs, even if percentages stabilize to four decimal places. **High iteration count does not equal high assumption validity.** Round sensibly when reporting and emphasize the largest sources of uncertainty.

## 10. Two-Way Forecasting: "When Will It Finish?" vs. "Will It Make the Deadline?"

The same completion distribution answers two different management questions:

~~~mermaid
flowchart TD
    A["Scope, throughput data,<br/>and quality assumptions"] --> B["Generate completion-time<br/>distribution per model"]
    B --> C{"Decision question"}
    C --> D["Fixed deadline?<br/>Compute P(finish by deadline)"]
    C --> E["Pick risk tolerance?<br/>Read P50/P85/P95 marks"]
    C --> F["Need a time window?<br/>Compute interval probability"]
    D --> G["Update scope, options,<br/>and risk management"]
    E --> G
    F --> G
~~~

### Question 1: "For this scope, when does completion likelihood reach at least 85%?"

Answer with a percentile: "Under our model and stated assumptions, **the P85 mark** is end of week X."

### Question 2: "If we must launch before date D, what are our odds?"

Answer with cumulative probability: "The model shows an **x% likelihood of hitting milestone D** with current scope; late scenarios stem mainly from integration dependencies and throughput variance."

### Question 3: "What must be trimmed to raise odds of hitting date D?"

Re-simulate using **grounded scope options**. Example:

| Option | What changes | What to verify |
| --- | --- | --- |
| A — keep full scope | All 18 items as-is | Probability of hitting deadline and delay consequences |
| B — deliver early value slice | Keep 11 essential items; defer 7 enhancements | Do the 11 items actually deliver usable behavior and meet quality? |
| C — adjust capacity | Add QA capacity or remove bottleneck | Does added capacity actually raise throughput, or raise coordination overhead? |
| D — shift timing | Keep quality and scope; choose later P85/P95 mark | How are opportunity cost, partner obligations, and business value affected? |

**Never shrink the model's item count by cutting mandatory work** such as authorization, security, correctness testing, needed migrations, or compliance checks. When proposing narrower product scope, state clearly **what users actually receive**.

## 11. Forecasting Scope When Time Is Fixed

Finding when a fixed backlog ends is not always the goal. Sometimes a team faces an immovable launch date and must answer:

> "In the next four weeks, at our chosen confidence level, roughly how many fairly similar items can the team finish?"

This is a **fixed-time volume problem**, distinct from how many weeks N items take.

If weekly throughput is random variable Xᵢ, total completed over four weeks is:

\[
S_4=X_1+X_2+X_3+X_4
\]

The team simulates the distribution of **S₄** and asks:

- What is the probability of finishing **at least 12 items** in four weeks?
- At an 85% safety requirement, what is the maximum forecastable item count?
- **Which** items form a usable value slice, rather than just hitting a ticket count?

Using the section 7 illustration: over four weeks, the probability of finishing **at least 3 stories** is 91.28%—identical to finishing a **3-story scope by week 4**. Changing scope to 4 or 5 stories requires recalculating; never scale linearly from 3 stories.

**Scope decisions always require Product Owner and Developer dialogue on value, dependencies, and Definition of Done**; raw item forecasts do not know which items matter most.

## 12. Cycle Time, Item Percentiles, and Service Level Expectation

Kanban commonly uses the **cycle time distribution** of similar items to set service expectations.

Illustrative example: out of 40 completed items of the same class, 34 reached Done within **10 working days**. Empirical observation:

\[
\frac{34}{40}=85\%
\]

The team can use this signal to communicate a **Service Level Expectation (SLE)** such as: "For this class of work and current measurement boundaries, we expect most items to finish within 10 working days; history shows 85% of sampled items met that mark."

However:

- 40 observations do not guarantee exactly 85% of future items hit that mark.
- An item waiting 11 days is a signal to investigate, **not proof** all items will slip similarly.
- A **single-item** SLE cannot convert into "85% chance all 10 items finish in 10 days"; that is a different event.
- If an item started days ago, **age-conditioned remaining-time forecasts** require separate consideration rather than mechanically reusing start-of-work distributions.

### Combining SLE with WIP Management

When a work item's **age** nears or exceeds the typical completion zone, the team proactively asks: where is it blocked, should we swarm to finish before pulling new work, or is external coordination needed? Improving flow and right-sizing WIP shifts future cycle time distributions, requiring **updates to SLEs and forecasts**.

## 13. Scope and Capacity Assumptions: Major Sources of Uncertainty

Many forecast misses stem not from bad probability math, but from assuming **scope and capacity stay fixed** when reality changes.

### Four Common Sources of Variation

| Source | Signs | Effect on forecast |
| --- | --- | --- |
| **Scope growth** | Discovered bugs to fix, new business rules, compliance asks, added stories | Increases remaining workload; completion distribution shifts later |
| **Capacity shifts** | Leave, incident rotation, losing key staff, onboarding newcomers | Future throughput may diverge from history |
| **Changing item traits** | Remaining stories are harder or carry heavier dependencies | Raw item counts may underestimate effort |
| **Quality / rework** | Integration bugs, design rework, flaky tests | Heavy time consumed without showing up as new Done items |

### Modeling Scenarios

You do not immediately have to assign probabilities to events lacking data. Start with three conditional scenarios:

| Scenario | Assumptions | Message to convey |
| --- | --- | --- |
| **Scope holds steady** | Only agreed stories, no emergent constraints | Baseline conditional forecast |
| **Scope grows** | Extra stories added from newly discovered rules or required fixes | Percentile marks move later; new work must be counted honestly |
| **Capacity drops** | Member pulled to incidents, holidays, or extended dependency waits | Must use adjusted throughput distribution or new-capacity forecast |

If stakeholders want a **blended forecast** across scenarios, scenario weights need real basis; never invent "30% bad, 50% average, 20% good" just for a neat chart.

### Avoid "Double-Counting" Risk

If historical throughput already includes weeks with normal leave and bug fixing, and the model subtracts full leave and bug time again, forecasts turn overly pessimistic. Conversely, sampling only peak weeks without operational overhead turns overly optimistic. Clarify **which risks are already baked into history and which are new**.

## 14. Evaluating Forecast Reliability

A probabilistic forecast is not automatically trustworthy just because it says "Monte Carlo." Build verification habits:

### 14.1. Audit Source Data

- Are there enough representative observations for upcoming work?
- Are zero-completion weeks included?
- Are Ready, Doing, and Done boundaries consistent?
- Did review policies, CI, staffing, or Definition of Done change?
- Are started items that never closed missing from history?

### 14.2. Backtest Against Past Forecasts

A helpful check is **backtesting**: using data available at an earlier point to forecast a subsequent period, then comparing against actual outcomes—taking care never to leak future info into inputs.

Example:

1. At the start of a past week, take only the backlog and throughput history **known at that moment**.
2. Generate P50/P85/P95 forecasts for that period's defined scope.
3. Observe actual completion timing, noting whether scope shifted.
4. Repeat across multiple windows to see whether P85 hits roughly as often as expected.
5. Analyze big misses: missing scope growth, radically different remaining items, measurement errors, or extended dependencies?

**One project missing P85 does not prove the model broken**: an 85% forecast leaves ~15% chance of exceeding the mark when well-calibrated. Yet if P85 forecasts repeatedly hit only 40–50% of the time, inspect data and assumptions instead of blaming "bad luck."

### 14.3. Separate Two Layers of Uncertainty

- **Natural process variation:** weekly throughput fluctuates even in a relatively stable system.
- **Model or future-knowledge uncertainty:** unknown shifts when hiring, changing architecture, or discovering new rules.

Historical Monte Carlo mainly captures the variation present in the input data/model. It **does not automatically cover unmodeled events**. Communicating forecasts must explicitly call out uncertainties sitting outside the model.

## 15. Updating Forecasts on a Cadence Instead of Freezing One Date

In Agile, forecasts should be **inspected and adjusted** as new data or major shifts arrive. Update frequency depends on risk, decision lead time, and measurement lag.

~~~mermaid
flowchart TD
    A["Define goals, scope,<br/>and accepted risk level"] --> B["Collect throughput/cycle time<br/>and dependency updates"]
    B --> C["Generate forecast distribution<br/>with clear assumptions"]
    C --> D["Present P(hit deadline),<br/>percentiles, and options"]
    D --> E["Deliver value slices,<br/>gather technical & product feedback"]
    E --> F{"Did scope, data,<br/>or capacity shift?"}
    F -->|Yes| G["Update baseline,<br/>model, and forecast"]
    F -->|Negligibly| H["Re-check on<br/>agreed cadence"]
    G --> D
    H --> D
~~~

### Example Update Schedule

| When | What to review |
| --- | --- |
| When Product Backlog is refined, or big stories split/merged | Do remaining item counts and types still compare cleanly to history? |
| End of a Sprint or weekly in Kanban | Fresh throughput, work item age, blockers, and true Done scope |
| When a key technical risk is confirmed or retired | Should scenarios, backlog order, or end milestones change? |
| When staffing, holidays, or testing/release policies shift | Do capacity distributions and wait times still hold? |
| Before an external commitment decision | Odds of hitting target date, accepted risk level, and fallback plans |

**You do not need to regenerate full reports daily** when work and data have barely moved. What matters is that decision-makers always know **which point-in-time snapshot of scope and data** backs the forecast.

## 16. Connecting with Scrum, Kanban, XP, and Agile

### Scrum: Forecasts Support Sprint Planning and Product Management

The Scrum Guide does not mandate story points, velocity, or Monte Carlo. In Scrum, Developers select work for the Sprint based on goals, capacity, and Product Backlog understanding; the Product Owner is accountable for maximizing value and ordering the backlog.

Probabilistic forecasting helps:

- Discuss **scope options** to meet the Sprint Goal and Product Goal.
- Make transparent the impact of Product Backlog changes or work missing the Definition of Done.
- Project multi-Sprint horizons for a batch of items, **without replacing** Sprint-by-Sprint inspection and adaptation.
- Avoid turning velocity into a mandatory quota or individual comparison metric.

For two-week Sprints, historical Done stories per Sprint can forecast remaining Sprints, provided stories and Definition of Done stay consistent. When targeting calendar dates, factor in holidays and how Sprint boundaries align with release milestones.

### Kanban: Using Flow Data and Improving the System

Kanban directly surfaces **throughput, cycle time, WIP, and work item age**, serving both forecasting and bottleneck detection. When WIP limits and explicit policies stabilize flow, throughput and duration distributions shift, requiring model updates too.

Teams can use **SLE** for single-item duration and throughput forecasts for item batches. Never conflate those two probabilities or apply one blanket number across distinct work classes.

### XP: Improving Technical Stability of Forecasts

When tests are flaky, code resists change, or integration happens late, Done history swings wildly and rework spikes. TDD, refactoring, continuous integration, code review/pair programming, and small releases help **catch bugs early, avoid big rework waves, and yield steadier delivery**.

Still, **technical stability does not prove product value**. Backlog completion forecasts must pair with user feedback to avoid delivering an unwanted solution "right on time."

### Agile Values in Updating Forecasts

- **Early feedback:** use small slices to learn faster about needs and risks.
- **Incremental:** prioritize a usable Increment instead of waiting for 100% of an epic.
- **Transparency:** state percentiles, model limits, unknowns, and unfinished work clearly.
- **Adaptation:** adjust backlog ordering and plans when new data contradicts assumptions.
- **Continuous improvement:** measure forecast quality, miss reasons, and workflow bottlenecks.

## 17. Running Case Study: Forecasting the "Resume Learning" Feature Release

An e-learning team wants to ship a useful user flow: logged-in learners can resume the exact lesson they left off on. Through refinement, the Product Owner and Developers split the epic into slices:

| Work group | Example | Nature |
| --- | --- | --- |
| **Core value** | Save progress, show "Resume Learning" button, open exact lesson within valid account scope | Required for usable experience |
| **Mandatory quality** | Authorization, accurate data-access tests, invalid-progress handling | Cannot be cut merely to lower item count |
| **Experience extensions** | Cross-device resume, empty-progress helper, completed-course edge cases | Can be prioritized by demand and risk |
| **Technical risks** | Concurrent updates, network drops, legacy data migration | Needs early verification if impact is high |
| **Measurement** | Resume events, lesson-find time, progress-loss bugs | Needs defining to learn from users |

Suppose the **minimum release scope** is set at 12 relatively small items, with mandatory quality requirements included. The team has relevant yet variable weekly throughput history. Never compute "12 / average 4 = exact 3 weeks" and promise delivery.

### 17.1. Choosing Forecast Questions

Stakeholders have two needs:

1. "If we release to a pilot learner group on milestone D, what is the **probability of hitting the date**?"
2. "If we want **at least an 85% completion probability**, what date should we set?"

To answer, the team fixes the start date, 12-item scope, Done criteria, holidays, and API dependencies, and checks whether history matches the upcoming period before generating the model distribution.

### 17.2. Example Forecast Report Table

The following percentages **are purely hypothetical to illustrate report structure**, not an executed simulation or derived from a real team:

| Milestone from forecast date | Completion probability for 12 items (illustrative) |
| --- | ---: |
| End of week 3 | 35% |
| End of week 4 | 63% |
| End of week 5 | 84% |
| End of week 6 | 94% |
| End of week 7 | 98% |

In this illustrative table, **P85 lands at week 6**, not week 5, because week 5 reaches only 84%. If the organization accepts ~80% odds, week 5 is worth considering; if ~95% is desired, look toward week 7 per the table.

The team should never just say "P85 = 6 weeks" without conditions: the forecast assumes 12 stable items, representative throughput history, and stable major dependencies. If a key API remains unconfirmed, flag that unmodeled risk separately.

### 17.3. Turning Forecasts into Product Decisions

The Product Owner can weigh:

- **Keep all 12 items** and publish a milestone matching the risk tolerance of delay.
- **Split into two releases:** ship single-device "Resume Learning" (Done) to the pilot group first, then expand cross-device.
- **De-risk dependencies early** or spike data-sync risks if major rework is plausible.
- **Adjust the date or messaging** if desired timing clashes with probability and quality.

Once the first slice ships, gather real feedback: do learners spot the button, land on the right lesson, and resume smoothly? **Completion forecasting** and **value validation** are two distinct yet linked learning loops.

### 17.4. What Changes After One Week?

Suppose actual output drops below expectations due to an unknown data bug. The forecast update must:

1. Count only items genuinely meeting Done—never add "nearly done" work.
2. Log the new bug as scope growth or rework rather than hiding it from the backlog.
3. Check whether low throughput reflects normal variance or shifted capacity/model assumptions.
4. Regenerate the forecast distribution from current remaining items and conditions.
5. State risk-mitigation steps and the next review checkpoint.

The right message is: "The forecast milestone shifted due to new evidence," **not** "Agile lets us drop all commitments" or "keep the old date and cut testing."

## 18. Communicating Forecasts to Stakeholders

### Short Meeting-Ready Template

> "As of this update, scope is **N items requiring Done to count complete**. Based on verified workflow data, our model projects an **x% likelihood of completing before deadline D**; P85 lands at **D₂**. Current scope excludes/includes risks around ... To raise odds of hitting the deadline, the team proposes two options: shipping a smaller value slice or resolving dependency ... We will update on ..."

Never drop a bare chart into chat without context. Recipients must know **what event is forecast, the probability of which event, what data was used, and which decision is requested**.

### Report Table Template

| Field | Required content |
| --- | --- |
| **Goal and Done criteria** | Which behaviors are strictly required; mandatory quality standards |
| **Forecast snapshot date/time** | When scope and data were captured |
| **Remaining scope** | Item count plus exclusions and undefined work |
| **Data source** | Throughput/cycle time window; filtering rules; zero-Done weeks |
| **Model** | Historical resampling, capacity scenarios, or other method |
| **Deadline probability** | P(complete no later than date D) |
| **Percentile marks** | P50, P85, P95, or stakeholder-agreed levels |
| **Limits and unmodeled risks** | Scope growth, holidays, dependencies, sparse data |
| **Action options** | Hold, trim to valuable slice, unblock dependencies, shift date, adjust staffing |
| **Update cadence and owner** | When forecast is revisited and who communicates decisions |

### Answering Three Tough Questions

**"Why won't you just give me one single date?"**  
We can pick a single planning milestone, such as P85, provided it is explicitly understood as carrying **probability and conditions**. A lone date hides risk.

**"If P85 can still miss, isn't forecasting useless?"**  
Not at all. A well-calibrated 85% forecast is expected to miss occasionally. Check whether data and assumptions matched, long-run coverage holds across forecasts, and scope shifts or unmodeled incidents occurred.

**"Why not just add a one-week buffer to be 100% sure?"**  
Adding a buffer can be prudent, yet **never guarantees 100% certainty** by tacking on an arbitrary number. Weigh percentiles, delay costs, value scope, and unmodeled tail risks instead.

## 19. Common Mistakes

### 19.1. Attaching a Probability to a Top-Down Chosen Date

"We want the 30th, so the chance is 90%" reverses logic. Probability must be calculated or grounded **from models and data**, not inferred from wishes.

### 19.2. Treating Averages as Certain Dates

If average throughput is 4 items/week and 20 items remain, 20/4 yields a preliminary 5-week mark—**not** a guaranteed completion date or probability. Variance and remaining scope can stretch the tail.

### 19.3. Saying "The P50–P95 Range Has 95% Probability"

P50 and P95 are **two percentile points**. The probability between them depends on the distribution, boundaries, and discrete mass points—never assume it equals 95%.

### 19.4. Dropping Zero-Throughput Weeks

If the team had weeks completing zero items due to QA waits or incidents, deleting them without solid justification biases the model overly optimistic.

### 19.5. Counting Wildly Different Stories Equally Without Checking

A tiny label-edit story and a database-architecture migration differ drastically in time and risk. Item-count forecasting works only when **future item distributions resemble history**; otherwise split classes, clarify scope, or change methods.

### 19.6. Treating Story Points as Hours or Cross-Team Standards

Story points are a relative convention of one team if used. "Team A did 40 points, Team B did 20, so A is twice as fast" is baseless when conventions differ.

### 19.7. Using Single-Item SLE to Forecast an Entire Project

"85% of items finish in 10 days" does not mean "85% chance all 20 items finish in 10 days." Model total flow, WIP, dependencies, and remaining time properly.

### 19.8. Forgetting Scope Growth, Bugs, and Unfinished Work

Forecasting 20 items when 8 new rules emerge—without updating scope on the chart—misses even if throughput predictions were spot-on.

### 19.9. Treating Many Simulation Runs as Proof of Accuracy

A million simulated trials built on bad assumptions produce a million scenarios **under bad assumptions**. Data quality and validation matter far more than iteration count.

### 19.10. Changing Measurement Rules Mid-Stream While Comparing Old Numbers

If last week Done meant QA-verified and this week Done means code-complete, rising throughput does not prove faster delivery. Keep boundaries stable or annotate shifts.

### 19.11. Turning Forecasts into High-Pressure Quotas

If contributors are judged solely on "hitting P50," they close tickets prematurely, split artificially, or hide risks. Use forecasts to **learn, decide, and remove blockers**, protecting quality and psychological safety.

### 19.12. Failing to Update When New Facts Arrive

A month-old forecast goes stale as teams change, backlogs grow, or data bugs surface. Transparency is not defending old dates at all costs; it explains **why probabilities and action plans shifted**.

## 20. Practice Exercises

### Exercise A — Express Probabilities Accurately

Using the illustrative distribution in section 7, evaluate:

1. "There is a 74.6% chance all three stories finish **no later than** end of week 3."
2. "74.6% of the work will be finished in week 3."
3. "The P85 mark is end of week 4."
4. "At P95, the project is guaranteed to finish in five weeks."
5. "The probability of landing in weeks 3–5 must subtract the chance of finishing before week 3."

**Hints:** (1), (3), and (5) are accurate under the model setup; (2) confuses completion probability of total scope with percent of work done; (4) turns 95% into certainty. Even when math fits the model, real forecasts still rest on assumptions.

### Exercise B — Simple Probability Calculation

Suppose each week the team completes either **1 or 2 items**, each with **50%** probability, assuming independent weeks. **3 items** remain.

1. List all throughput pairs across two weeks.
2. What is the probability of completing **at least 3 items after two weeks**?
3. If an 85% threshold is required, is two weeks sufficient?

**Reference answer:** Four equally likely pairs are (1,1), (1,2), (2,1), (2,2). The last three reach at least 3 items, giving **3/4 = 75%**. Two weeks falls short of 85% under this model.

### Exercise C — Diagnose a Broken Forecast

A team forecasts finishing 15 stories in five weeks from history. After two weeks:

- 4 stories are truly Done; 5 stories are in progress.
- The Product Owner added 3 stories after discovering mandatory authorization rules.
- One Developer moved to incident support.
- Remaining stories carry heavier integration than the historical baseline.

State:

1. How remaining scope must be redefined to avoid miscounting items.
2. Which model assumptions shifted.
3. Should the team reuse historical throughput unchanged? Why or why not?
4. What scenarios and message should go to stakeholders?
5. Can a safe value slice ship earlier without skipping authorization?

**Hints:** In-progress items **never automatically count as Done**. Account for both scope growth and reduced capacity; reassess historical representativeness. Scope-trimming options are valid only when remaining pieces deliver value and satisfy mandatory standards.

### Exercise D — Write a Forecast Report

Use the short template below with **sourced** figures (or state clearly if hypothetical):

~~~text
Definition of complete:
Remaining scope and item splitting:
Start date / time unit:
Throughput / cycle time source:
Distribution generation method:
Probability of finishing before deadline D:
P50 / P85 / P95 marks:
Time range and corresponding probability (if needed):
Key assumptions:
Unmodeled risks:
Options to hold / trim scope / clear dependencies / shift date:
Update schedule and responsible owner:
~~~

A strong report **explains probabilities in plain language** and separates observed data from uncertain assumptions.

## 21. Pre-Publication Forecast Checklist

- [ ] Stated clearly **what event is being forecast**: Done, release, or outcome.
- [ ] Remaining scope is listed, defined, and **excludes no mandatory quality work**.
- [ ] Aligned start/end milestones, working days vs. calendar weeks, units, and boundaries.
- [ ] Historical data is suitable; zero-throughput weeks and aging unfinished items are included.
- [ ] Accounted for differences in item size/type, dependencies, capacity, and holidays.
- [ ] Chose an explainable model avoiding false precision.
- [ ] Separated **probability of hitting date D**, **percentile milestones**, and **interval probability**.
- [ ] Did not equate percentiles with percentage of work completed.
- [ ] Did not treat P85/P95 as guarantees or misuse the term "confidence interval."
- [ ] Flagged risks that may sit **outside the data or model**.
- [ ] Scope-adjustment options preserve user value and Definition of Done.
- [ ] Compared past forecasts against actuals once data suffices to improve the model.
- [ ] Product Owner, Developers, and stakeholders understand **trade-offs across time, scope, and risk**.
- [ ] Assigned owner and update cadence when conditions change.
- [ ] Metrics improve the system rather than serving as context-free individual scorecards.

## 22. Further Reading and Conclusion

- [Manifesto for Agile Software Development](https://agilemanifesto.org/): values and principles of incremental delivery, collaboration, and responding to change.
- [The Scrum Guide](https://scrumguides.org/): Product Backlog, Sprint Planning, Sprint Goal, Increment, and Definition of Done; Scrum requires no specific estimation method.
- [The Kanban Guide](https://kanbanguides.org/): workflow, WIP, throughput, cycle time, work item age, and Service Level Expectation.
- [Kanban University](https://kanban.university/): practical resources on flow, forecasting, and Kanban service delivery.
- Douglas W. Hubbard, *How to Measure Anything* (multiple editions): thinking about measuring uncertainty and making probabilistic decisions.
- Daniel S. Vacanti, *Actionable Agile Metrics for Predictability* (2015): practical view of flow distributions, predictability, and cycle time metrics.

**Key takeaway:** Agile forecasting is valuable not because it turns the future certain, but because it **represents uncertainty honestly enough to make better choices**. Whenever saying "x% chance of finishing before date D" or "P85 is week X," always pair it with **the forecast event, data, assumptions, scope, quality standards, and update plan**. The earlier a team delivers value, measures flow consistently, and learns from real feedback, the better forecasting serves as an improvement tool rather than unfounded promises.
