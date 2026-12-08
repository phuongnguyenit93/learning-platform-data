# Avoiding Using Metrics to Rank Individuals or Force Higher Output Volume

A software team wants to speed up delivery. A manager starts publishing a weekly report listing **commits, completed story points, closed bugs, and pull requests per developer**, ranking the top scorer. Initially, all numbers climb. Within a few Sprints, Developers split commits smaller just to raise counts; owners of hard items score poorly; few teammates offer pairing because pairing hours disappear from the table; testers hesitate to file bugs because it makes reports look bad. Customers still wait longer and post-release defects rise.

This is the classic paradox of **turning measurements into reward-and-punishment targets**. A metric built to expose problems loses value once people are forced to optimize that number itself. In Agile, measurement is not meant to prove who looks "busiest," but to **generate evidence helping the team understand workflow, quality, and user outcomes, then select appropriate improvements**.

This lesson belongs to the **Agile Metrics** chapter of the **AGILE_DEVELOPMENT** module. Concepts such as user stories, Product Backlog, Scrum, Kanban, XP, early feedback, and shipping Increments all connect to how data should be read. The focus is **avoiding using metrics to rank individuals or force output volume**, while showing how to use data responsibly at team and system levels.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the **learning and improvement purpose** of Agile metrics.
2. Distinguish **activity, output, flow, quality, outcome, and impact**, noting each category's limits.
3. Analyze why **story points, velocity, commit counts, lines of code, closed bugs, or PR counts** are not reliable measures of individual productivity.
4. Describe **metric gaming, local optimization, eroding collaboration, and hidden risk** when metrics become coercive KPIs.
5. Properly read **WIP, throughput, work item age, cycle time**, completion distributions, and forecasting conditions.
6. Combine flow metrics with **quality, user value, reliability, and sustainable pace**.
7. Design a metric specifying **decision question, formula, data sources, limits, users, and anti-abuse rules**.
8. Discuss individual performance using **context, contributions, and multi-angle feedback** instead of mechanical rankings.
9. Build small improvement trials evaluating both intended outcomes and side effects.

## 2. First Question: Measuring to Decide What?

A dashboard can hold dozens of charts yet stay useless if it drives no decisions. Before picking a metric, complete the sentence:

> **"We want to know ______ so that we can decide ______."**

Examples:

| Question to answer | Useful metric or evidence | Decision it can inform |
| --- | --- | --- |
| Why do PBIs often miss Done inside a Sprint? | Work item age, wait times, blocker reasons, DoD | Limit WIP, improve reviews or earlier testing |
| Are learners enrolling in workshops more smoothly? | Valid completion rate, user feedback, support tickets | Keep, revise, or drop a UI change |
| Are bugs caught too late? | Bug types, detection stage, post-release escapes | Add tests at the right layer, speed up CI feedback |
| Is the delivery forecast trustworthy? | Cycle time distribution, historical throughput, volume variance | Pick suitable scope and commitment levels |
| Where is the team overloaded? | WIP, interrupts, queue times, focus feedback | Stop starting new work, clear bottlenecks |
| Did a change destabilize the system? | Error rate, latency, incidents, business data checks | Halt rollout, roll back safely, fix bug |

If nobody knows who will act on a metric, consider **not collecting extra data just to "have full KPIs."** Collection has real costs: implementation, maintenance, privacy, interpretation, and misuse risk.

### 2.1. Metrics Are Signals, Not Verdicts

**Rising cycle time** can reflect long review queues, a complex item, environment trouble, or tackling an essential risk. The number signals **investigate**, not who worked poorly.

**Rising reported bugs** may mean falling quality, or that testing caught defects before users saw them. Check **severity, timing, scope, and escaped defects**, never concluding whoever found bugs is "blocking progress."

## 3. Distinguishing Activity, Output, Flow, Quality, and Outcome

Different metric groups answer different questions:

| Group | What does it measure? | Example | What can it not prove? |
| --- | --- | --- | --- |
| **Activity** | How many actions were performed? | Commits, meeting hours, PRs, test runs | Value or work quality |
| **Output** | How much was built/finished per rule? | Done PBIs, builds, features | Whether users met goals |
| **Flow** | How does work traverse the system? | WIP, throughput, work item age, cycle time | Does not measure product value on its own |
| **Quality** | Are results reliable and risk-managed? | Escaped bugs, incidents, risk-based tests, DoD | Whether user needs were right |
| **Outcome** | How did near-user behavior or experience change? | Valid enrollment rate, ticket drops | Long-term impact isn't guaranteed automatically |
| **Impact** | Durable benefit toward broader goals | Higher participation in fitting workshops | Cannot attribute causality to one isolated edit |
| **Sustainability** | Can the system and people sustain pace? | Overload, interrupts, recovery ability | Individual effectiveness from one survey score |

**No single metric captures "good Agile."** Teams need balanced evidence compact enough to act upon.

### 3.1. Example: Output Up While Outcome Fails

A team splits one large PBI into 20 tiny cards, closes 18, and reports rising throughput. Yet the real enrollment flow stays incomplete and users gain no new capability. Watching only closed cards could reward **multiplying counted units**, not shipping better software.

### 3.2. Example: Activity Down While Results Improve

Two Developers spend time pairing to fix a tricky transaction bug; personal commit counts drop. Meanwhile they share knowledge, add integration tests, and prevent post-release data corruption. Activity-only reports make **vital contributions invisible**.

## 4. Why Ranking Individuals With Agile Metrics Backfires

Software development is **interdependent and collaborative**: one change spans domain clarification, design, coding, review, testing, operations, and feedback. Final outcomes rarely map cleanly to one person via tool footprints.

### 4.1. Commit Counts Do Not Equal Productivity

One person might:

- Push 30 commits trying ways to patch a minor bug.
- Squash edits into 2 clean commits after pairing.
- Review designs and prevent critical bugs while making zero commits.
- Delete thousands of duplicated lines to make the codebase maintainable.

Rewarding **commit counts** pushes people to maximize counted actions instead of understanding, verification, and delivery.

### 4.2. Lines of Code Can Reward Complexity

Adding unnecessary abstractions grows line counts; deleting dead code and refactoring shrinks them. **Lines of code are not a steady unit of value**, and differences in tech, frameworks, or complexity make comparisons meaningless.

### 4.3. Closed Bug Counts Can Reward Poor Triage and Priorities

Closing 20 minor cosmetic bugs does not automatically outweigh fixing one data-loss defect. A tester surfacing many bugs pushes open counts up—often **essential feedback**, not individual failure.

### 4.4. Merged PR Counts Miss Collaboration Quality

One complex PR needing security review takes far longer than ten doc-typo PRs. Pairing, onboarding juniors, incident response, and CI work create huge value absent from PR tallies.

### 4.5. Story Points Are Not "Individual Output Units"

Teams often use story points as **relative estimation** reflecting size or uncertainty by internal rule. They are not hours, pay grades, skill scores, or cross-team standards.

If a manager demands "every Developer finish 20 points per Sprint," teams may:

1. Inflate point estimates so identical work carries bigger numbers.
2. Avoid helping, reviewing, or technical cleanup because those lack points.
3. Cherry-pick easy PBIs and dodge risky, vital work.
4. Toss testing over the wall to look finished earlier.
5. Hide bad forecasts out of fear of performance reviews.

**Story points are a conversation tool about work, never a test score for humans.**

## 5. When a Metric Becomes a Target, Behavior Shifts

Measurement governance often cites **Goodhart's law**: when a measure becomes the primary optimization target, its link to what we truly care about weakens. In software, the problem lies not in the number itself, but in **using it as a reward-and-punishment lever**.

### 5.1. Common Consequence Chain

~~~mermaid
flowchart TD
    A["Pick proxy metric: completed story count"] --> B["Turn into leaderboard / bonus-penalty"]
    B --> C["People optimize whatever is counted"]
    C --> D["Fake splitting, dodging risk, hiding bugs, less help"]
    D --> E["Numbers climb while quality/collaboration drop"]
    E --> F["Management decides from distorted data"]
    F --> B
~~~

Not every target causes distortion. Risk surges when **context-free numbers substitute for holistic outcomes**, especially when personal pay or status hinges on them.

### 5.2. Common Forms of "Gaming"

| Coercive KPI | Beautifying behaviors that emerge | Side effects |
| --- | --- | --- |
| Done PBI count | Split work into tiny cards or weaken Done bars | No usable value slices shipped |
| Story points/Developer | Inflate estimates, cherry-pick easy work | Weak forecasts, risk avoidance, fractured teamwork |
| Closed bug count | Favor easy bugs, close and reopen | Severe defects linger |
| Test pass rate | Delete/skip flaky tests, tweak assertions green | Loss of regression detection |
| Mandatory extreme coverage | Write assertions verifying nothing meaningful | High cost, bugs still escape |
| Super-low review time | Rubber-stamp approvals, skip tough critiques | Design and security risks |
| 100% staff utilization | Zero room for help, learning, incidents | Growing queues and burnout |
| Zero incidents allowed | Stop logging, reclassify incidents | Outages persist invisibly |
| Rising deploy count | Ship empty deploys or split artificially | Busy activity without outcomes |

### 5.3. Good Behaviors Can Temporarily Worsen Metrics

- Team starts testing earlier → detected bugs **rise**.
- Team pauses new starts to clear old bugs → short-term throughput **drops**.
- Team caps WIP → "everyone busy" share **drops** while cycle time improves.
- Team tackles one complex, valuable PBI → fewer stories reach **Done**.
- Team refactors → time without new features **rises** while recurring bugs drop.

**If metrics trigger hasty judgment, teams get punished for doing the right thing.**

## 6. Measure at System and Team Levels, Not Individual Scores

Most flow metrics mean the most across **the whole value-delivery system**. Outcomes depend on many factors beyond any single person: Product Backlog rules, test environments, approvals, complexity, incidents, dependencies, and PBI slicing.

### 6.1. Example: Why "Productivity" Hardly Maps to Individuals

Suppose a workshop-registration item involves:

- Product Owner clarifying registration policy.
- Developer A writing the API.
- Developer B co-designing concurrent transactions with A.
- Developer C building integration tests.
- Security specialist reviewing access checks.
- Another reviewer catching a data-inconsistency risk.
- Operations preparing alerts.

Asking "what percentage of value did each person produce?" from commit counts is a question **that data cannot reliably answer**. Value comes from **collaborative flow**.

### 6.2. Individuals Still Need Feedback and Growth

**Not ranking people with metrics does not mean skipping performance reviews.** Career feedback can draw on:

- Soundness of technical decisions and evidence-backed risk handling.
- Delivery reliability suited to role and available support.
- Collaboration, reviews, mentoring, and knowledge sharing.
- Accountability during incidents or unfavorable findings.
- Learning and growth over time.
- Direct observation of work, multi-source feedback, and context.

Tool signals **can aid concrete conversations**, such as noticing a Developer has sat blocked too long. Yet **never feed them automatically into scorecards or pay formulas** stripped of human context.

### 6.3. Distinguish Accountability From Blame

Developers owe accountability for changes they introduce; teams need ways to investigate, fix, and learn from defects. Yet if an organization penalizes "bugs attributed to commit authors," people gain incentives to **hide or shift blame**.

Healthy accountability focuses on **remediating impact, transparent evidence, and improving systems**.

## 7. Scrum and the Limits of Velocity and Story Points

Scrum is an empirical framework built around **Product Goal, Sprint Goal, Increment, artifacts, events, and accountabilities**. The Scrum Guide never mandates story points or velocity; teams may adopt various data-informed forecasting techniques.

### 7.1. What Is Velocity When Used?

In some teams, **velocity** is story points of PBIs **meeting the Definition of Done** in one Sprint under an internal scale.

Example:

| Sprint | Points of genuinely Done PBIs |
| --- | ---: |
| 1 | 18 |
| 2 | 22 |
| 3 | 17 |
| 4 | 21 |

Descriptive average:

\[
\bar{v}=\frac{18+22+17+21}{4}=19{,}5\ \text{points/Sprint}.
\]

This informs **next-Sprint scope discussions in the same context**, yet never implies Sprint 2 was "best" or each person must hit 19.5 points.

### 7.2. Why Not Compare Velocity Across Teams?

Two teams can score one PBI as **3 points** and **8 points** due to differing scales and baselines. Teams carrying heavy mandatory tests, legacy code, or dependencies differ even more.

Even **within one team**, velocity shifts with:

- Leave, on-call, incidents, and support.
- Quality/DoD changes.
- Uncertainty and unfamiliar PBI types.
- PBI slicing and estimation shifts.
- Staffing or tech changes.

**Using velocity to rank or coerce growth ruins estimation itself.**

### 7.3. Burndown Charts Are Not Contests Either

A Sprint Burndown helps visualize expected remaining work, yet hides whether PBIs truly meet DoD, hit bottlenecks, or face feedback requiring Sprint Backlog adaptation.

Forcing charts to slope neatly deters Developers from logging newly uncovered work or performing needed checks. Scrum prizes **transparency, inspection, and adaptation**, not ideal graph shapes.

### 7.4. Cautious Usage

- Use **the team's own data** to inform forecasts, never comparing people.
- Log changes in staffing, work types, and Done criteria.
- Prioritize **Sprint Goal and valuable Increments** above points.
- Never credit points for code missing DoD.
- When plans miss, ask "what did we learn?" instead of "who scored few points?"

## 8. Kanban: Four Core Flow Measures

Kanban manages flow through **visualizing work, limiting WIP, pull rules, and inspecting real data**. Core metrics include:

| Metric | Pragmatic definition | Helpful question |
| --- | --- | --- |
| **WIP (Work in Progress)** | Work items started per policy yet unfinished | Are too many items open concurrently? |
| **Throughput** | Work items completed per unit of time | How many items does the system actually finish? |
| **Work item age** | Time an open item has elapsed since starting | Which items risk waiting too long? |
| **Cycle time** | Time a completed item took from defined start to end | How long does finishing an item take in actual distribution? |

### 8.1. Measurement Boundaries Must Be Defined

If Team A times cycle time from **coding start** to **merge**, while Team B times from **PBI start** to **DoD**, the two numbers measure different journeys.

Even in one team, shifting Done definitions or slicing habits bends charts **without real improvement**. Every analysis should state:

- Start and finish marks.
- Counted work item types.
- Policies for blocked time and canceled items.
- Observation window.
- Any workflow or completion-bar changes.

### 8.2. Throughput Is Not "Per-Developer Productivity"

Throughput of **5 PBIs/week** cannot be divided by headcount for individual output when PBIs vary in size or dependencies. Ask instead **"How many items of this kind does this flow typically finish under similar conditions?"**

### 8.3. WIP Signals System Choices

When 10 PBIs open yet only 2 reach Done, adding coders can bloat testing queues further. Inspect **bottlenecks and wait times**, rather than assuming Developers lack effort.

## 9. Cycle Time Must Be Read as a Distribution

Averages mask stuck items. Suppose eight finished PBIs had cycle times (days):

~~~text
2, 3, 3, 4, 5, 5, 8, 18
~~~

Mean:

\[
\bar{c}=\frac{2+3+3+4+5+5+8+18}{8}=6\ \text{days}.
\]

Yet **7/8 items finished in 8 days or less**, while one took 18 days. Reporting solely "average cycle time 6 days" buries the 18-day delay worth investigating.

### 9.1. Conditional Service Level Expectation (SLE)

From history, a team can state:

> "Among PBIs with similar traits, roughly **85% finished in 9 days or less** in the prior observation period."

This is a **probabilistic service expectation**, not a pledge every item finishes within nine days. State data scope, item types, Done bars, and uncertainty. Never project an eight-item figure onto high-risk projects.

### 9.2. Work Item Age Enables Action Before It Is Too Late

Cycle time is known fully **only after completion**. Work item age tracks **unfinished items**, helping spot:

- PBIs waiting too long on reviewers.
- Integration tests blocked by environments.
- Unconfirmed business rules.
- Hard items lacking teammate support.

When an item ages, ask **"what needs unblocking?"** rather than "is the assignee slow?"

### 9.3. Never Shift States Just to Beautify Age

Resetting start dates whenever cards change columns or closing/reopening tickets artificially shrinks age/cycle time. Keep consistent policies and observe **the entire value flow**.

## 10. Little's Law: Understanding Queues, Not Creating Personal KPIs

In statistically steady workflow models, **Little's Law** connects average in-system work, completion rate, and traversal time:

\[
\text{Average WIP}\approx\text{Average Throughput}\times\text{Average Cycle Time}.
\]

For instance, a steady flow averaging **4 items/week** throughput and **2-week** cycle time holds average WIP near:

\[
4\times2=8\ \text{items}.
\]

### 10.1. Necessary Conditions

This holds meaningfully only when:

- System boundaries and units align.
- Arrivals/departures are observed long enough without unbounded buildup.
- Averages reflect a relatively steady state.
- Very different work types or wildly shifting periods are not mixed.

**Never use the formula to demand individuals "process two more items daily."** If testing is congested, starting more work simply raises WIP and waits.

### 10.2. Interpreting Improvements

Cutting WIP does not magically simplify every bug. Yet for comparable work and Done rules, **curbing new starts and prioritizing finishing** is usually a worthwhile experiment to cut wait times.

Good trials measure **cycle time, bugs, blocked time, and user outcomes** before/after, not WIP alone.

## 11. Forecasts Are Not Coercive Output Quotas

Organizations legitimately need forecasts for business dates, events, or dependencies. Historical data helps, yet forecasts **never mean people must force numbers to match at any cost**.

### 11.1. Throughput Forecasting Example

Suppose a team finished over six recent weeks:

| Week | Items meeting Done per policy |
| --- | ---: |
| 1 | 4 |
| 2 | 6 |
| 3 | 3 |
| 4 | 5 |
| 5 | 4 |
| 6 | 6 |

Mean:

\[
\frac{4+6+3+5+4+6}{6}\approx4{,}67\ \text{items/week}.
\]

With 20 comparable items remaining, simple division yields **roughly 4.3 weeks at historical average speed**. That **is not a guaranteed finish date**, as remaining items may be larger, buggier, or dependent.

### 11.2. Making Forecasts More Trustworthy

- Segment items by size/risk when differences matter.
- Inspect throughput distributions, not just means.
- Factor seasonality, holidays, incidents, staffing, and Done rules.
- Consider probabilistic simulations from history when samples and assumptions suffice.
- Present **scenarios, assumptions, and confidence**, avoiding false precision.
- When new evidence arrives, **update forecasts openly**.

**Never use forecasts to pressure teams into "hitting the item count" via lower quality or chronic overtime.**

## 12. Quality Metrics: Safeguards When Speeding Up

Tracking only throughput or velocity invites pushing bugs to Sprint end or post-release. Pair with quality evidence:

| Quality signal | What it can reveal | Limitation |
| --- | --- | --- |
| **Post-release escaped bugs** | Risks missed before reaching users | Depends on traffic and reporting |
| **Open severe bugs** | Risks needing authorized resolution | Cannot sum unequal severities equally |
| **Rework rate** | Work returning from misunderstanding, missing tests, integration errors | Some loops reflect healthy learning |
| **CI/build failures** | Changes breaking verification | Includes infra and flaky issues |
| **Test reliability** | Can test signals support decisions? | Green passes miss uncovered areas |
| **Coverage** | Code lines executed by tests | Measures neither assertion depth nor all risks |
| **DoD compliance** | Do Increments meet completion bars? | Keep DoD steady rather than lowering |
| **Incidents and recovery** | User impact and restoration capability | Needs consistent context and tiers |

### 12.1. More Reported Bugs Can Be Good News

Suppose a team once tested only at Sprint end, and now runs integration tests on merge. Bugs caught **during development** rise from 8 to 15 while production escapes fall. Never claim quality dropped just because "bug count rose."

Inspect **lifecycle stage, severity, fix duration, and user impact**.

### 12.2. Never Measure "Bugs Caused Per Person"

Bugs arise from multiple causes: vague requirements, design, test environments, dependencies, and reviews. Ranking commit authors by bug counts drives people to:

- Dodge hard work or legacy modules.
- Deflect bugs onto other teams.
- Hide issues and skip writing tests.
- Argue "whose fault" instead of preventing recurrence.

Evaluate quality **across the product-building system and user impact**, not personal bug scoreboards.

## 13. Outcome Metrics: Connecting to User Value

A user story "As a learner, I want to register for a workshop" can be technically complete while real value still awaits live verification.

### 13.1. Outcome Hypothesis

> "If registration is simplified with clear confirmation status, eligible learners will complete enrollment easier, contact support less, and hit zero data errors."

Signals:

| Type | Example |
| --- | --- |
| **Primary outcome** | Share of valid enrollment journeys confirmed successful |
| **Experience** | Observing learners complete tasks, status comprehension |
| **Support** | "Am I enrolled?" tickets scaled by usage volume |
| **Quality guardrail** | Zero over-capacity bookings; zero data leaks |
| **Ops guardrail** | Timeouts and latency within acceptable bounds |
| **Team evidence** | Risk-focused tests, review and operations feedback |

### 13.2. Rates Need Numerators and Denominators

Example:

\[
\text{Completion rate}=
\frac{\text{Valid started journeys with confirmed enrollment}}
{\text{Total valid started enrollment journeys}}\times100\%.
\]

Clarify retries, multi-day journeys, sold-out requests, ineligible users, bots, missing logs, and source-of-truth confirmation.

Never treat **button clicks** as successful enrollments since users click repeatedly after errors.

### 13.3. Outcomes and Causality

Rising completion post-release might come from the new UI, or from:

- More open workshop seats.
- Shifts in learner cohorts, devices, or traffic channels.
- Marketing campaigns or seasonality.
- Updated event logic counting differently.
- Fewer errors after fixing a downstream dependency.

**Never claim causality solely from before/after moves.** Observe, research, or run appropriate experiments while noting uncertainty.

## 14. Operational and Delivery Metrics: Never Rank Individuals

Operations teams track **deployment frequency, lead time for changes, change failure rate, and time to restore service**, common in delivery/operations performance discussions alongside service reliability.

### 14.1. Read Signals at System Level

| Signal | System question | Must not infer |
| --- | --- | --- |
| **Deployment frequency** | How often can we ship small edits safely? | Whoever deploys more is better |
| **Change lead time** | How long from code mark to live environment? | Shortest lead time writes best code |
| **Change failure rate** | How many changes cause remediated failures per rule? | Someone with higher failure rate is worse |
| **Time to restore service** | When disrupted, how fast do we recover? | On-call staff must fix every outage in X minutes |
| **Reliability/SLO** | Does service meet user needs and agreed targets? | High uptime means every feature is useful |

Scope these to a **service or build/run team**, never pay KPIs tied to commit authors.

### 14.2. Example: Why Comparing Teams Also Fails

Team A runs a low-risk UI service deploying multiple times daily. Team B manages sensitive data requiring strict audits and vendor coordination; it deploys less often while maintaining high trust.

Ranking **deploy counts** to score B below A ignores purpose, complexity, legal obligations, and architecture. Even on one service, splitting one change into three deploys adds zero value.

## 15. Sustainable Pace and Developer Experience

Teams can lift short-term throughput via **chronic overtime, cutting rest, or skipping learning**. That is rarely sustainable effectiveness.

### 15.1. Signals to Read Alongside Outputs

- Interruptions from incidents or urgent demands.
- Wait times for permissions, environments, reviews, and decisions.
- Ability to get focused stretches for hard problems.
- Signs of overload and unsustainable pace.
- Knowledge sharing, onboarding support, and backup coverage.
- Daily build/test reliability and tooling friction.
- Clarity of goals, decision rights, and priorities.

### 15.2. Never Use Sentiment Surveys to Rank

An anonymous survey "How disrupted was your focus this week?" helps teams improve when:

- Purpose and usage are explained upfront.
- Sample size prevents identifying individuals.
- No sensitive personal info is forced.
- Respondents face zero retaliation for flagging issues.
- Results drive action like cutting meetings, fixing environments, or on-call policies.

Conversely, tying personal surveys to rewards/penalties **destroys honest feedback**.

### 15.3. Aim Is Not Constant "100% Utilization"

When everyone's schedule is packed and WIP is high, urgent requests wait endlessly. Systems need **room to absorb variability, collaborate, learn, and fix defects**, not maximizing "allocated hours."

## 16. A Balanced Metric Set: Enough to Learn, Not Enough to Oppress

Teams do not need dozens of KPIs. Start from **one user goal**, one or two workflow metrics, and quality guardrails.

| Question | Illustrative evidence | How to read |
| --- | --- | --- |
| **Creating user outcomes?** | Valid registration success rate; UX feedback | Outcome; verify denominators and representativeness |
| **Delivering complete slices?** | PBIs meeting DoD/Sprint Goal | Quality output, not just code complete |
| **Where is flow stuck?** | WIP, work item age, queue time, cycle time | Investigate bottlenecks, never blame people |
| **Is quality protected?** | Severe bugs, escaped defects, data accuracy | Guardrail against cutting checks for throughput |
| **Is service reliability healthy?** | Error rate, latency, incident status | Reject outcome gains bought via system risk |
| **Is the pace sustainable?** | Safe survey, interrupt time, overload | Improve system and work rhythm |

**Good metrics do not all climb endlessly.** Falling WIP can be good; rising early bug detection can be good; steady throughput alongside rising quality can be major progress.

### 16.1. Balance Before Setting Targets

If aiming to lower cycle time, ask:

- Will post-release bugs rise?
- Might Done weaken in quality-harming ways?
- Will overtime or person dependencies rise?
- Will users actually get value sooner?

Without these checks, local optimization breeds **quality debt and eroding collaboration**.

## 17. Metrics Need a "Measurement Contract"

To prevent misreading or abuse, key metrics need brief definition notes.

~~~text
METRIC NAME:
PURPOSE / DECISION QUESTION:
MEASURED SUBJECT: Team / service / product / workflow
UNIT: Items, days, rate, incidents, user journeys...
START / END BOUNDARIES:
NUMERATOR / DENOMINATOR (IF RATIO):
DATA SOURCES:
INCLUDED WORK ITEM TYPES / USER GROUPS:
EXCLUSIONS / RETRIES / CANCELLATIONS:
TIMEFRAME AND REVIEW CADENCE:
LIMITATIONS AND UNCERTAINTY:
DATA QUALITY OWNER:
DECISIONS SUPPORTED:
GUARDRAILS TO READ ALONGSIDE:
PROHIBITED USES:
DEFINITION REVIEW MILESTONE:
~~~

### 17.1. Example Throughput Definition

**Name:** Weekly throughput of PBIs meeting DoD.

**Boundaries:** Items confirmed Done under shared policy; counted once upon true completion. Canceled or split items logged per agreed rules.

**Used for:** Assessing relative completion capability in steady spans, informing WIP choices, scoping forecasts.

**Prohibited uses:** Ranking Developers; comparing teams with different DoDs or PBI slicing; paying bonuses by item count.

**Guardrails:** Post-release bugs, wait times, team health, and user outcomes.

**Limits:** Item counts do not capture size; changing PBI splitting changes counts without altering value.

### 17.2. Example Cycle Time Definition

**Name:** PBI cycle time from active execution start to DoD completion.

**Used for:** Spotting long-waiting items, reading distributions, grounding SLEs.

**Prohibited uses:** Declaring Person A taking 7 days is worse than Person B taking 3 days on unrelated problems.

**Limits:** Segment work types when complexity differs sharply; note DoD or flow changes.

## 18. Privacy and Trust When Collecting Data

Engineering tools routinely log commit authors, online presence, review counts, chat activity, and keyboard events. **Having data does not mean organizations should surveil individual productivity.**

### 18.1. Responsible Practice Principles

1. **Clear purpose:** what decision does this data solve?
2. **Minimum necessary:** can flow be measured at team level without storing personal micro-activity?
3. **Transparency:** participants know what is collected and how it is used.
4. **Access control:** who sees raw data and reports?
5. **Retention limits:** never hoard sensitive data indefinitely.
6. **Avoid false inference:** never treat online status, keystrokes, or IDE hours as productivity proof.
7. **Anti-retaliation:** logging bugs, friction, and feedback never brings punishment.
8. **Policy/law compliance:** respect organizational labor, data, and privacy rules rather than assuming admin tools grant unlimited rights.

### 18.2. "Anonymous" Does Not Guarantee Unidentifiability

In a three-person team, displaying "who edited module A Sunday night" lets teammates infer identity despite hiding names. Weigh **team size, data-linking risks, and display granularity**.

### 18.3. Line Between Risk Management and Excessive Surveillance

Tracing who approved a security edit or ran a deployment is vital for **audits, incident response, and engineering accountability**. Yet **safety auditing** differs completely from inferring "someone committing at 22:00 works harder than someone committing at 15:00."

Activity timestamps reveal nothing about task difficulty, personal circumstances, or collaborative contributions.

## 19. Asking Meeting Questions Without Turning Numbers Into Blame

The exact same data can fuel **learning** or trigger **defensiveness**.

### 19.1. Contrasting Question Pairs

| Individual-pressuring framing | System-improving framing |
| --- | --- |
| "Who had the longest cycle time this week?" | "Which items are aging and why are they blocked?" |
| "Why did A finish fewer points than B?" | "What threatens the Sprint Goal and what help does the team need?" |
| "Who caused the most bugs?" | "Which defect types escape checks and where should we prevent them?" |
| "Why isn't everyone logging 8 coding hours/day?" | "Which dependencies, incidents, or context switches fracture our focus?" |
| "This team deployed twice while that team deployed ten times!" | "Can we safely shrink change batch sizes on this system?" |
| "How do we raise Done PBIs by 30% next month?" | "What limits completion capability and desired user outcomes?" |
| "Why did QA log 12 more bugs?" | "What risks did early testing catch before reaching users?" |

### 19.2. Data-Informed Conversation Example

> **Facilitator:** "Over three weeks, work item age of PBIs awaiting review climbed. What data explains why?"
>
> **Developers:** "Two data PBIs needed specialist review; PRs were huge, and one reviewer covered on-call incidents."
>
> **Product Owner:** "Top priority is delivering accurate registration. Let's defer secondary filters temporarily to free verification capacity."
>
> **Team:** "Next week, let's split PRs smaller and review data edits earlier. We'll watch age, escaped bugs, and Sprint Goal impact."

This conversation **never ducks accountability**, yet avoids blaming one person when root causes sit in system capacity.

### 19.3. Never Force Immediate Explanations on Dashboards

An odd blip often needs investigation before concluding. If asked "why did throughput dip yesterday?", sometimes the honest answer is **insufficient data**, especially with small samples or varying item sizes.

## 20. Metric Inspection Cadence: Frequent Enough to Act

Metrics carry different feedback lags. Checking at the wrong cadence causes **overreacting to noise** or **acting too late on urgent risks**.

| Cadence / trigger | What to check | Usually appropriate decision |
| --- | --- | --- |
| **Daily or when flow clogs** | Work item age, WIP, blockers, red CI, critical bugs | Help finish old work, fix defects, clear dependencies |
| **Within Sprint** | Progress to Sprint Goal, near-DoD PBIs, new risks | Developers adapt Sprint Backlog |
| **Sprint Review** | Done Increments, Product Goal, user/stakeholder feedback | Product Backlog and next priorities |
| **Sprint Retrospective** | Queues, recurring defects, test reliability, collaboration | Trial verifiable process improvements |
| **Weekly/monthly per service** | Cycle time distribution, defect trends, release reliability | Fix bottlenecks, tune capacity and rules |
| **Post-severe incident** | Impact, detect/restore times, failure conditions | Immediate response and preventive fixes—don't wait for Sprint |
| **Product research cycles** | Outcomes, UX, retention, actual behavior | Keep/revise/drop hypotheses, reorder backlog |

Not everyone must attend every sync. What matters is **evidence reaching people with authority and ability to act**.

### 20.1. Daily Data Is Not a Productivity Roll Call

Developers' Daily Scrum inspects Sprint Goal progress and adapts plans. It is not a venue for proving work hours or commit counts to management.

Teams can ask: **"How do we collaborate today so a PBI meets DoD?"** instead of "How many cards did you close yesterday?"

### 20.2. Avoid Concluding From One Bad Day

If throughput dips for one day, items may simply be mid-flight at cutoff time. Watch **multi-cycle trends**, work types, and risks; never enforce daily quotas like "at least three cards Done daily," which drives fake splitting.

## 21. Designing Dashboards for Decisions Rather Than Leaderboards

A good dashboard need not have many charts. It must **answer questions, surface exceptions, and connect to action**.

### 21.1. Pragmatic Dashboard Layout

| Area | Content | Audience | Question |
| --- | --- | --- | --- |
| **Value goals** | Primary user outcomes, support feedback | Product Owner, Developers, stakeholders | Solving real problems? |
| **Delivery capability** | Throughput, cycle time distribution, work item age | Delivery team, planners | Where is flow waiting? |
| **Quality** | Severe defects, escapes, CI status, DoD | Developers, testing, operations | Trading verification for speed? |
| **Service reliability** | Error rate, latency, incidents and alerts | Developers, operations, product | Are releases causing harm? |
| **Sustainable capacity** | Aggregated feedback on environment, dependencies, overload | Team and improvement supporters | What blocks learning and steady pace? |
| **Recent decisions** | Hypotheses, trials, owners, review dates | Accountable parties | What actions followed from data? |

### 21.2. Elements to Avoid

- **"Top 10 Developers by commits"** tables.
- Lists of people with "fewest closed bugs" lacking severity/context.
- Ranking Scrum Teams by total story points.
- Heatmaps of individual online hours.
- Counting every review or comment for rewards/penalties.
- Opaque composite "Agile Score 0–100" indices lacking clear math and purpose.

These incentivize **optimizing tool footprints instead of outcomes** and suppress candid problem reporting.

### 21.3. Example Dashboard Decision Flow

~~~mermaid
flowchart TD
    A["Signal shifts on dashboard"] --> B{"Data and definition trustworthy?"}
    B -->|"Not yet"| C["Audit source, sample, measurement boundaries"]
    B -->|"Yes"| D{"Severe risk to users?"}
    D -->|"Yes"| E["Respond immediately per authority"]
    D -->|"No"| F["Analyze context + qualitative feedback"]
    F --> G["Propose small improvement hypothesis"]
    G --> H["Execute + monitor guardrails"]
    H --> I["Verify results and update decision"]
    I --> A
    C --> A
~~~

A dashboard creates zero value if it ends at **"red tile → name who's responsible"** without investigation and improvement.

## 22. End-to-End Scenario: Workshop Registration Team

**Context:** A Scrum Team spanning business to testing and operations is building learner self-registration for workshops. The Product Goal aims at accurate seat booking, clear status, and cutting manual support.

Seeing last Sprint hit **18 story points** instead of the forecasted 25, a manager wants to:

1. Publish per-Developer point and commit scorecards.
2. Mandate 20% higher output per person next Sprint.
3. Defer several integration tests to "avoid slowing down."
4. Make Done story count the primary success measure.

### 22.1. Analyzing the Proposals

| Proposal | Risk | Alternative framing |
| --- | --- | --- |
| Personal ranking via points/commits | Points miss value; hard-item owners, pairers, reviewers suffer | System evaluation, contextual professional feedback |
| Mandate +20% output | Spikes WIP, avoids risk, erodes quality, games data | Find wait causes, run small trials |
| Drop integration tests | Misses concurrency or permission bugs | Slice smaller, keep high-risk tests, speed up pipeline |
| Count only Done stories | Encourages fake PBI splits and hides outcomes | Inspect DoD, quality, delivery time, and learner results |

If a race condition lets **two learners book the last seat**, a failing integration test is the feedback protecting users. Cutting tests for faster points **trades user risk for a pretty KPI**.

### 22.2. Reframing the Question

The team aligns on a practical question:

> "How can learners receive a reliable registration flow **sooner**, while cutting review/integration waits and preserving quality?"

Collected data shifts away from **who looks busiest** toward:

- How many slices **truly met DoD**?
- Which PBIs are aging, and why?
- How long do review, testing, and environments wait?
- Which defect types surface late?
- Are learners booking smoothly and understanding status?
- Is the team working overtime to sustain numbers?

### 22.3. Two Hypothetical Observation Periods

Figures below are **illustrative examples only**, not real study findings:

| Metric per four-week period | Period A — before | Period B — after |
| --- | ---: | ---: |
| PBIs meeting DoD | 18 | 20 |
| Median cycle time (days) | 11 | 8 |
| Observed high-percentile cycle time (days) | 20 | 14 |
| Items awaiting review/test at period end | 9 | 4 |
| Severe defects escaping to production | 4 | 1 |
| Valid registration journeys started | 400 | 480 |
| Journeys confirmed successful | 230 | 360 |
| Registration-status support tickets | 24 | 16 |
| Days with extended overtime | 8 | 3 |

Keep **windows consistent**; PBI mix may differ and the periods may differ by more than one change.

### 22.4. Analyzing Output

Done PBIs rose from **18 to 20 in four weeks**, roughly:

\[
\frac{20-18}{18}\times100\%\approx11{,}1\%.
\]

Yet **you cannot conclude the team worked 11.1% harder**, since sizes, risks, and slicing may differ. It merely suggests completion capacity in that observed context.

### 22.5. Analyzing Flow

Median cycle time fell from 11 to 8 days; many items traversed faster in Period B. Still verify:

- Did start/end marks stay fixed?
- Were PBI sizes and types comparable?
- Check items waiting in review/test.
- Ensure high percentiles used sufficient items and identical math.

**Lower wait times on a chart do not mean every individual typed code faster.**

### 22.6. Analyzing Outcomes

Period A completion rate:

\[
\frac{230}{400}\times100\%=57{,}5\%.
\]

Period B:

\[
\frac{360}{480}\times100\%=75\%.
\]

Descriptive gap is **17.5 percentage points**. Results look encouraging, yet require verifying events, seasonality, traffic sources, seat availability, and concurrent edits.

### 22.7. Analyzing Quality and Sustainability

Severe production escapes fell from 4 to 1, and extended overtime days fell. Both suggest improved **sustainable delivery**, though small samples and measurement rules still need auditing.

Counting only Done PBIs would hide what mattered most: **learners registered smoothly, risks fell, and the team paid less overtime cost**.

## 23. Verifying Real Improvement Beyond Pretty Charts

Suppose the team tried:

- Slicing PBIs into smaller valuable increments.
- Capping WIP in review/test.
- Holding three-amigo alignment (business–dev–QA) before coding.
- Adding integration tests for last-seat races.
- Earlier reviews and continuous integration.

### 23.1. Mechanisms That Could Explain Results

| Change | Expected mechanism | Verification signal |
| --- | --- | --- |
| Reduce WIP | Fewer waiting items, focus on finishing | Work item age, blocked time, cycle time |
| Smaller PBIs | Earlier feedback, cut large rework | Item size, DoD timing, late bugs |
| Early business clarity | Fewer requirement misunderstandings | Revision loops from misread specs, team interviews |
| Fitting integration tests | Catch data bugs sooner | CI catches vs. production escapes |
| Earlier reviews | Cut waits and improve design | Queue time, PR size, post-merge bugs |

These are **mechanism hypotheses**, not causal proof. Staffing, workload, dependencies, or complexity shifts may also contribute.

### 23.2. Keep Unfavorable Signals Too

If cycle time drops while **flaky tests rise**, surface it. If tiny PBIs push **integration overhead up**, investigate. Good decisions never bury data just because it spoils a tidy success story.

### 23.3. Measured Conclusion

> "Period B metrics show **improving trends** in completion time, outcomes, and escaped defects within the observed sample. We will continue tracking over more cycles, auditing data consistency, and upholding quality guardrails rather than using results to raise individual point quotas."

This conclusion stays careful and **drives the next step**.

## 24. When Leadership Wants Quantitative Targets: Proposing Responsibly

Organizations have legitimate needs for forecasts, budgets, and results. **Not ranking individuals** does not mean rejecting all measurable goals. Distinguish:

| Goal type | Example | Safeguard |
| --- | --- | --- |
| **User goal** | More eligible learners finish valid enrollment | Define denominator, quality, and segments |
| **System improvement goal** | Cut review wait time via experiments | Watch WIP, bugs, team experience |
| **Reliability goal** | Cut permission defects or data incidents | Never beautify by hiding incidents |
| **Learning goal** | Test hypotheses why learners abandon | Accept "hypothesis disproven" outcomes |
| **Forecasting goal** | Clarify odds of hitting milestone with selected scope | Present assumptions, intervals, and risks |

### 24.1. How Good Goals Differ From Punitive KPIs

A goal like "Cut review wait time for high-dependency PBIs" helps if:

- The team understands the **business rationale**.
- They hold authority to improve process and clear hurdles.
- Nobody demands massaging numbers to hit thresholds.
- Quality guardrails and sustainable pace stay protected.
- Stakeholders revisit goals when context shifts.

By contrast, **"Every Developer must raise merged PRs by 20%"** is an easily gamed proxy lacking value grounding.

### 24.2. When a Target Is Missed

Good reviews ask:

1. Which initial assumptions missed?
2. Did new factors hit—incidents, security demands, staffing shifts?
3. Did quality drop or rework rise?
4. Did the team receive real help clearing impediments?
5. Should scope, plan, measures, or practices change?

**Missing a number amid shifting context never suffices to blame individual effort.**

## 25. Comparing Teams: Sometimes Needed, Very Easy to Get Wrong

Leadership may need to see **where to invest**. Comparing flows to spot shared bottlenecks differs completely from **ranking winners and losers**.

### 25.1. Differences to Account For

- Product goals and demand volatility.
- System types: UI apps, core data, platforms, integrations.
- Security, legal, performance, and operational risks.
- Tech maturity and technical debt.
- Availability of test environments, vendors, and partner teams.
- Definitions of items, cycle time, and Done.
- Team composition, onboarding stage, or restructuring.

### 25.2. Comparing to Spot Under-Supported Systems

Suppose three teams all wait on one shared staging environment. High wait data across all three points to **an infrastructure bottleneck needing investment**, not three incompetent teams.

Similarly, a team with slow incident resolution because it lacks log access needs **safer access workflows**, not harsher individual quotas.

### 25.3. Never Turn Benchmarks Into Punitive Standards

Benchmarks help when definitions and contexts align; otherwise they create fake precision. Nor do industry averages automatically dictate **mandatory targets for every team, system, and period**.

## 26. Evaluating Individual Contributions More Fairly

Separate **measuring system effectiveness** from **developing an individual's career growth**.

### 26.1. Factors Worth Discussing

| Angle | Suitable evidence examples | Avoid |
| --- | --- | --- |
| **Problem solving** | Risk analysis, reasoned design choices, verified results | Counting minor assigned tickets |
| **Quality** | Fitting tests, thorough reviews, fixing incident root causes | Counting "bugs caused" without context |
| **Collaboration** | Pairing, mentoring, helping team hit shared goals | Penalizing non-commit hours |
| **Ownership and learning** | Acting on feedback, updating plans, growing skills | Rewarding confident promises lacking evidence |
| **Positive impact** | Cutting wait points, spreading shared knowledge, protecting users | Crediting all team outcomes to one person |
| **Accountability** | Candor on defects, collaborating on fixes and lessons | Fostering fear of reporting issues |

### 26.2. Example-Based Feedback, Not People Labels

Instead of **"Your productivity is low with only 6 commits,"** say:

> "On two recent integrations, key dependencies surfaced to the team only near the deadline. Let's look at those cases, what led up to them, and how to help flag them earlier."

Conversely, if that person flagged risks early yet waited on another department's access approval, focus the conversation on **unblocking the system**.

### 26.3. Never Dismiss "Hard-to-Measure" Contributions

Mentoring, incident support, refactoring, and maintaining test environments create massive value even without dedicated product PBIs. Recognize them via **evidence and multi-source feedback**, rather than forcing everything into story points.

## 27. Two-Sprint Improvement Trial Without Forcing Output

**Problem:** PBIs regularly stall in review and integration tests near Sprint end; leadership considers demanding higher velocity.

**Alternative hypothesis:** Capping WIP, slicing vertically small, and involving testing from the start will let the team **ship DoD-compliant Increments sooner and more reliably** without overtime or skipping checks.

### 27.1. Illustrative Plan

| Timing | Activity | Evidence |
| --- | --- | --- |
| Before Sprint 1 | Lock Done definition, cycle time boundaries, current data, and privacy safeguards | Baseline and data limitations |
| Start of Sprint 1 | Pick one troubled flow, e.g., workshop registration | Sprint Goal and small hypothesis |
| During Sprint 1 | Limit WIP, review early, integrate and test slice-by-slice | WIP, age, blocked time, defects |
| End of Sprint 1 | Inspect DoD Increment, Product Owner and user feedback if available | Quality output and initial outcome |
| Sprint 2 | Tune trial from evidence; avoid mechanical scaling | Stability, learning ability |
| End of Sprint 2 | Compare under identical definitions; note uncertainties | Decision to keep/revise/stop or continue |

### 27.2. Guardrails

Do not deem the trial successful if:

- Severe or data defects rise.
- Mandatory tests are dropped or DoD lowered to hit numbers.
- Team members work prolonged overtime.
- The Product Owner stops receiving valuable Increments.
- Card counts rise from fake splitting instead of complete slices.

### 27.3. Retrospective Questions

1. What helped items reach Done earlier?
2. Were items blocked by decision rights or environments?
3. Did PBI slicing genuinely bring feedback sooner?
4. Which defects still surfaced only at Sprint end?
5. Was the pace sustainable?
6. What should we **stop doing** instead of adding another process?

## 28. Sample Agile Metrics Usage Policy

A brief policy prevents improvement measurement from turning into surveillance or contests.

~~~text
PURPOSE:
  Use metrics to understand workflow, quality, and user outcomes.
  Support improvement decisions and conditional forecasting.

SUBJECT:
  Defined team / product / service / workflow.

PRINCIPLES:
  [ ] Every metric ties to a concrete decision question
  [ ] Publish definitions, sources, and limitations openly
  [ ] Read metrics in context alongside guardrails
  [ ] Pair quantitative data with qualitative discussion
  [ ] Never use proxy metrics for individual leaderboards
  [ ] Never compare teams using story points
  [ ] Never force higher throughput by lowering DoD / skipping tests
  [ ] Never judge individuals via online hours / keystroke counts
  [ ] Protect sensitive data and access controls
  [ ] Empower teams to flag issues and revise gamed metrics

WHEN A METRIC LOOKS ABNORMAL:
  1. Audit data and definitions
  2. Ask about context, risks, and work-type shifts
  3. Pick a small improvement hypothesis
  4. Set guardrails and collaborators
  5. Measure impact, log limits, and review

DISALLOWED DECISIONS:
  - Direct bonuses/penalties by commits, points, bugs, or PRs
  - Public staff rankings based on raw output volume
  - Hiding bugs or editing data to hit quotas
  - Exposing personal data unnecessary for measurement

POLICY OWNER:
REVIEW DATE:
~~~

This is a **learning template**, not a legal standard or mandatory Scrum/Kanban rule. Real policies must fit organizational governance, authority, and data-protection rules.

## 29. Common Misconceptions and Counterexamples

| Misconception | Potential consequence | Better understanding |
| --- | --- | --- |
| "More story points means better engineer" | Grading instead of forecasting, dodging hard work | Points are team-relative estimates, not individual scores |
| "Higher-velocity team is more mature" | Comparing incompatible scales | Inspect goals, Increments, and each team's context |
| "Commit count = productivity" | Fake commit splitting, skipping mentoring/reviews | Use commits to trace technical edits |
| "More lines of code means bigger contribution" | Bloated code, fewer refactors | Value structure, correctness, and maintainability |
| "Few reported bugs means high quality" | People may fear logging bugs | Inspect escapes, detection conditions, and reliability |
| "High coverage guarantees zero bugs" | Unthought-of risks go untested | Coverage is one signal, not a certificate |
| "Fast PR approval means great code" | Rubber-stamp reviews | Balance review latency and thoroughness |
| "Everyone must be 100% busy" | WIP, queues, and burnout rise | Optimize flow and responsiveness, not busyness |
| "Forecasts are contracts hit at all costs" | Erodes quality and games data | Forecasts carry uncertainty; update as learning grows |
| "Rising throughput guarantees value" | Tiny cards closed without usable behavior | Inspect DoD, outcomes, and guardrails |
| "Individual cycle time measures skill" | Ignores risk, dependencies, difficulty | Use cycle time for workflow analysis |
| "No data may enter career reviews" | Loses evidence-based feedback | Concrete examples aid coaching, not mechanical scores |
| "Every improvement must raise a metric" | Ignores cost/guardrails | Cutting bugs or raising trust with flat output still wins |
| "Use psychological safety surveys to grade staff" | Destroys trust, produces dishonest answers | Aggregate safely, protect privacy |
| "More dashboard metrics are better" | Unclear where to act, high upkeep | Keep few metrics tied to questions and decisions |
| "One good week proves the method works" | Premature verdict from tiny sample | Observe multiple cycles and state limits |
| "Leaderboards spark healthy competition" | People hoard easy work and stop helping | Foster shared goals and joint accountability |
| "Lowering Done bar to go faster is improvement" | Pushes quality debt onto users | Keep DoD, trim optional scope or smooth flow |
| "Night workers outperform daytime staff" | Invasive surveillance, bias | Online hours do not measure contribution |
| "No rankings means no performance management" | Lacks individual feedback and growth paths | Evaluate careers via evidence, context, and coaching |

## 30. Exercise 1 — Is a Developer Leaderboard Fair?

**Prompt:** A manager publishes:

| Person | Commits | Merged PRs | Story points tied to PBIs | Context |
| --- | ---: | ---: | ---: | --- |
| A | 36 | 12 | 23 | Many small edits and familiar PBIs |
| B | 8 | 3 | 10 | Co-debugged hard data bug and mentored newcomers |
| C | 15 | 5 | 14 | Covered incidents, fixed builds, reviewed security changes |

The manager plans to **rank A highest and B lowest** by total activity.

### Questions

1. Which numbers are activity, output, or estimates, and what are each metric's limits?
2. Why can you not conclude B performed worse than A?
3. Which contributions barely appear in the table?
4. If A had a severe post-release bug while B had none, can you simply flip the ranking? Why?
5. What evidence supports discussing each person's career effectiveness **without auto-scoring**?
6. Propose a team-level dashboard improving flow instead of individual rankings.

### Suggested Answers

There is zero basis to rank A/B/C by commits or points since **work types, applied skills, risks, and collaborative contributions differ**. Even with bug counts, one variable cannot assign an entire Increment's quality to one person. Instead of scorecards, examine **Sprint Goals, DoD, escaped bugs, waiting times, knowledge sharing, and concrete work feedback**.

Avoiding rankings does not mean all behaviors are equally good. Where accountability issues exist, feedback must cite **specific cases, impact, context, and improvement steps**, never crude proxies.

## 31. Exercise 2 — When Throughput Rises While Quality Falls

**Prompt:** Across two four-week periods:

| Indicator | Before KPI change | After rewarding PBI count |
| --- | ---: | ---: |
| Reported Done PBIs | 24 | 39 |
| PBIs actually meeting DoD on audit | 22 | 23 |
| Severe post-release defects | 2 | 7 |
| PBIs reopened for missing verification | 3 | 14 |
| Median work item age of open items | 6 days | 11 days |
| User support tickets | 15 | 31 |

### Questions

1. Which indicator looks improved if viewing only outputs?
2. Why does the gap between **reported Done** and **actually meeting DoD** matter?
3. Can you prove from this table alone that PBI-count rewards **caused** every issue?
4. Pick three guardrails to watch alongside throughput.
5. What changes to **metric usage** and **quality process** would you propose?
6. How prevent retaliation against people reporting bugs or bad data?

### Suggested Answers

Reported PBIs climbed from 24 to 39, yet **PBIs genuinely meeting DoD edged up only from 22 to 23** while escaped bugs and support tickets jumped. This signals **output metrics may have been gamed or Done bars slipped**.

This small table alone cannot prove PBI rewards were the sole cause, since other factors may vary. Still, it justifies **dropping single-KPI bonus/penalty rules**, auditing Done policies, checking bottlenecks, and investigating severe bugs before pushing speed.

## 32. Exercise 3 — Forecasting and Reading Workflow

**Prompt:** Six-week throughput: **4, 6, 3, 5, 4, 6 items/week**. 20 items remain in upcoming backlog. Eight finished PBIs had cycle times: **2, 3, 3, 4, 5, 5, 8, 18 days**.

### Questions

1. Compute historical mean throughput.
2. Compute mean cycle time; explain how mean hides the 18-day item.
3. Dividing 20 by mean throughput gives what meaning?
4. What conditions weaken that forecast?
5. If an open item has aged 15 days, what should the team ask instead of scoring the owner?
6. Should one SLE cover every PBI type?
7. If WIP climbs fast while throughput stays flat, what likely happens to waiting times?

### Suggested Answers

Mean throughput ≈ **4.67 items/week**; dividing 20 items yields **roughly 4.3 weeks under comparable conditions**, **not a guaranteed date**. Mean cycle time is **6 days**, yet the distribution includes an 18-day item, requiring tail inspection, open-item age, and blocker causes.

Shifts in work types, DoD, staffing, dependencies, or environments make history less representative. Data helps **update scope choices and clear hurdles**, never imposing rigid personal quotas.

## 33. Exercise 4 — Designing Metrics That Discourage Gaming

**Scenario:** Product Owner wants to know if the new UI helps learners register for workshops easier; operations watches timeouts; Developers worry flaky CI erodes trust; a manager asks for one lone KPI.

### Tasks

1. Pick **one primary product outcome**, defining numerator/denominator.
2. Pick **two quality and operational guardrails**.
3. Pick **two flow metrics** exposing queues.
4. Name one **qualitative** feedback source.
5. Identify one way the metric could be gamed and how to prevent it.
6. Specify who holds authority to adjust scope and who handles incidents.
7. State when and on what evidence the team will **revisit the hypothesis**.
8. Write one sentence explaining why **this outcome must not grade individual Developers**.

### Suggested Answers

A sensible metric set:

- **Outcome:** Share of valid started registration journeys confirmed successful, defining retries and timing clearly.
- **Guardrails:** Zero bookings exceeding capacity; timeout rates and permission risks within acceptable thresholds.
- **Flow:** Work item age and review/test waiting times; optionally cycle time.
- **Qualitative:** Observing learners verify status, support tickets, or interviews.
- **Anti-gaming:** Reconcile backend state against UI events; never substitute clicks for real enrollments.

Outcomes belong to the **product flow and usage context**, and cannot be attributed precisely to one Developer via commit or story counts.

## 34. Checklist Before Adding a Metric to a Dashboard

This checklist audits **purpose and misuse risk**, not a mandatory Scrum or Kanban artifact.

~~~text
PURPOSE
[ ] Tied to a concrete decision question needing data?
[ ] Can the team actually act on the signal?
[ ] Truly need a new metric, or does existing data suffice?

DEFINITION / DATA QUALITY
[ ] Units and start/end boundaries explicit?
[ ] Numerator/denominator explicit if a ratio?
[ ] Work types / user segments / time windows clear?
[ ] Checked missing, duplicate, retry, and schema shifts?
[ ] Limitations and uncertainty documented?

BALANCE
[ ] Includes outcome or value goal?
[ ] Includes flow metrics exposing bottlenecks?
[ ] Includes quality/security/ops guardrails?
[ ] Watches impact on team and sustainable pace?
[ ] Pairs with qualitative data and root-cause analysis?

ANTI-ABUSE
[ ] Never uses commits / PRs / bugs / story points for individual rankings?
[ ] Never uses velocity to compare teams?
[ ] Rewards/penalties avoid driving fake splits, hidden bugs, lower DoD?
[ ] Never stores/exposes personal data beyond necessity?
[ ] Process exists to handle gamed metrics?
[ ] Venue exists for teams to challenge context-free conclusions?

IMPROVEMENT
[ ] Designated data quality owner?
[ ] Scheduled milestone to review metric and hypothesis?
[ ] When metrics worsen, investigate before assigning blame?
[ ] Decisions logged and post-change impact verified?
~~~

If this checklist feels intimidating, start simply with **one important question, one or two signals, and one small action**. The point is building trust and learning, not adding bureaucratic gates.

## 35. Self-Check Questions

1. Why do commit counts, lines of code, and PR counts fail to reliably reflect individual productivity?
2. Distinguish **activity, output, flow, quality, outcome, and impact** with examples.
3. When a metric turns into a reward/punishment quota, what adaptive behaviors ruin measurement value?
4. Are story points a shared capacity benchmark across Scrum Teams? Why?
5. Does the Scrum Guide require every team to use velocity or story points?
6. Under what conditions can velocity aid team forecasting discussions?
7. How do the four flow metrics—WIP, throughput, work item age, cycle time—differ?
8. Why does work item age surface issues before completion?
9. What assumptions does Little's Law require? Why never turn it into a personal quota?
10. When average cycle time drops, which guardrails and data checks are needed?
11. If production bugs drop while CI-caught bugs rise, what might a team be improving?
12. Why doesn't high coverage prove tests cover all risks?
13. How can DORA-style metrics be abused if used to rank individuals or mismatched teams?
14. Name three signs of local optimization in software delivery flows.
15. Why measure **sustainable pace** alongside throughput?
16. When comparing two teams, which factors make numbers incompatible?
17. Does "never rank by metrics" mean "no individual performance feedback"?
18. What elements should a measurement contract define?
19. When a dashboard flashes bad numbers, should the first step be finding who's guilty or auditing data sources/definitions?
20. How do you design metrics that both inform decisions and minimize privacy intrusion?
21. Why pair quantitative data with interviews, reviews, and operational feedback?
22. How do you verify that an improvement reducing cycle time genuinely does not increase defects or burnout?
23. When management asks to raise story points per person by 20%, how would you propose reframing the goal?
24. Why can an **unchanged** metric still accompany a real improvement outcome?

## 36. Summary: Measure to Learn and Improve, Not to Create Misplaced Pressure

In Agile, **metrics are a learning tool**, not a complete measure of human worth. Story points, commit counts, lines of code, closed bug counts, and PR counts can be useful for certain engineering activities or traceability, yet **should never be used directly to rank personnel or pressure output increases**. Doing so readily incentivizes artificial task splitting, risk avoidance, reduced collaboration, and hiding problems.

Responsible measurement requires:

1. Starting from a **specific product goal or improvement question**.
2. Distinguishing **activity, output, workflow flow, quality, and user outcomes**.
3. Using **WIP, throughput, work item age, and cycle time** to understand the system rather than judge individuals.
4. Reading **distributions, measurement boundaries, and uncertainty** instead of only averages or a single Sprint.
5. Pairing **quality, reliability, security, and sustainable-pace guardrails**.
6. Keeping **a consistent Definition of Done** so volume does not rise by pushing unfinished work onto users.
7. Respecting privacy, keeping purpose transparent, and encouraging honest problem reporting.
8. Feeding data back into **conversations, decisions, experiments, and impact verification**.

When looking at a chart, ask: **"What is this number helping us understand about value and workflow, what factors are obscured, what wrong behaviors could it incentivize if turned into a KPI, and what improvement shall we test without sacrificing quality?"** That is the spirit of Agile measurement: **use evidence to collaborate better, deliver valuable Increments, and continuously improve—not to build human ranking leaderboards**.
