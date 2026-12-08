# Combining Qualitative Feedback With Usage Data

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **qualitative feedback** from **quantitative usage data**, recognizing the strengths, limits, and complementary value of each source in Agile product development.
2. Turn **Product Goals, user problems, and product hypotheses** into learning questions, feedback collection plans, and meaningful metrics.
3. Collect, synthesize, and interpret interviews, usage observations, feedback forms, and customer support reports without turning a few opinions into conclusions about all users.
4. Design **event tracking, funnels, cohorts, segmentation, and guardrail metrics** with clear denominators, timeframes, and data quality.
5. Combine evidence sources that sometimes **agree or conflict**, form causal hypotheses, and pick suitable experiments or product changes.
6. Use feedback in **Sprint Reviews, refinement, release planning, post-release reviews, and workflow improvement**, while protecting privacy and quality standards.

## 1. Why One Source of Feedback Is Not Enough

A team building an online learning platform just released a **"Resume learning"** feature. The dashboard shows lesson-open clicks from the home page increased. However, customer support receives several complaints: "I don't know which lesson was just saved," "The resume button isn't visible on my phone," and "I clicked it and got sent to an old lesson."

So has the feature succeeded or not?

Looking only at click counts, the team might declare success even though users clicked repeatedly out of confusion. Listening only to three complaints, the team might assume all learners hit errors even while thousands use it smoothly.

**Qualitative feedback** helps understand experience, mindset, context, and *why a behavior might occur*. **Usage data** helps observe *what happens, at what scale, and along what trend* within what is measurable.

> **Core mindset:** Use quantitative data to identify **patterns and scope of a problem**, and qualitative evidence to understand the **context and mechanisms that might produce those patterns**; test hypotheses before claiming causality.

Agile development is not merely shipping many updates; it is **delivering incrementally, getting early feedback, and adapting**. Combining evidence helps the team learn more reliably after each Increment or release.

### Three questions to keep separate

1. **Does the product work properly and meet quality standards?** Requires tests, Definition of Done, monitoring, and safety checks.
2. **Are users actually using it?** Requires events, funnels, cohorts, and trustworthy behavioral data.
3. **Does it help them achieve meaningful outcomes?** Requires interviews/observations, outcome metrics, conditional comparisons, and sometimes experiments.

A positive answer to the second question **does not automatically prove** the other two.

## 2. How Qualitative Feedback and Usage Data Differ

| Dimension | Qualitative feedback | Quantitative usage data |
| --- | --- | --- |
| **Strongest question** | **How and why** do users understand, expect, struggle, and decide? | **How much, when, for which group, and how does** recorded behavior change? |
| **Typical sources** | Interviews, task observations, usability tests, diary studies, open feedback forms, support tickets | Product events, funnels, aggregated operational logs, usage rates, cohorts, experiment results |
| **Form of evidence** | Contextual quotes, observed actions, recurring themes, outliers, contradictions | Counts, rates, distributions, trends, user groups, and time periods |
| **Strengths** | Discovers unasked needs, misunderstandings, motivations, and edge situations | Reveals scale, variability, affected segments, and behavior across repeat uses |
| **Limits** | Samples often small or self-selected; leading questions bias input; opinions ≠ behavior | Events can miss/misfire; behavior does not explain why; correlation ≠ causation |
| **Quality check questions** | Who was asked, in what context, doing what, any recruitment bias? | Who is in the denominator, how are events defined, any lost data or duplicate IDs? |

### "Qualitative" does not mean "gut feeling"

Observing a learner perform a scripted task, noting friction points, device conditions, and events that occurred is **methodical evidence**, even though it is not a statistical rate of the entire population.

### "Quantitative" does not mean "absolute objectivity"

A dashboard can be wrong when events fire twice, capture only tracking-consent users, miss users who crashed before an event fired, or count devices as unique people. **Definition and collection choices** always shape results.

## 3. Start From Product Goals, Not an Existing Dashboard

Before opening analytics tools, the team should answer:

- What is the **Product Goal or service goal**?
- Who is the user group needing help, and what problem are they facing?
- What **product capability** and **user outcome** is the upcoming change intended to create?
- Which assumptions must be tested rather than treated as fact?
- Which quality, data, and access-control risks must be protected?

### Example across three goal layers

| Layer | Example | How to verify |
| --- | --- | --- |
| **Product Goal** | Learners study continuously on common devices without losing confirmed progress | Track longer-term usage outcomes and reliability feedback |
| **Sprint Goal / short slice** | Logged-in learners can reopen their valid most-recent lesson from the home page | Increment meets DoD; permission/access tests; observe users completing flow |
| **Outcome hypothesis** | The "Resume learning" flow reduces time to find lessons and increases return-to-study | Task tests, cohort behavior tracking, and observation over time |

**Building a feature** is not the same as **proving increased return-to-study rates**. A short Sprint can deliver a usable capability, whereas long-term outcomes need more observation time.

### From goal to learning questions

> **Goal:** Make it easy for learners to resume studying.
>
> **Hypothesis:** A "Resume learning" button on the home page reduces effort to find the lesson again.
>
> **Qualitative questions:** Do learners notice the button and understand what "most recent lesson" means? When they have no saved progress, what do they expect?
>
> **Quantitative questions:** Among eligible learners who saw the button, how many clicked, how many opened successfully, and how fast did they get from home page to lesson?
>
> **Quality questions:** Does the API return data for the right authorized account, and handle errors without showing false success?

Once questions are clear, deciding which events to log and whom to interview becomes straightforward.

## 4. Distinguish Input Signals, Behavior, and Outcomes

Metrics measure different things. Never label every number "product impact."

| Signal group | Examples | Limits |
| --- | --- | --- |
| **Team activity / output** | Done stories, releases, PRs | Does not prove users received value |
| **Exposure / reach** | Eligible learners who saw the button in measured sessions | Does not prove comprehension or intent to use |
| **Engagement / action** | Clicking "Resume learning," CTR over impressions | Clicks can come from curiosity or errors; must inspect success |
| **Task success** | Successfully opening the right authorized lesson | Closer to immediate value, yet does not measure long-term learning |
| **User outcome** | Lesson-finding time drops; learners return to study as needed | Can be influenced by schedules, content, and other motivations |
| **Quality guardrails** | Authorization bugs, progress loss, crashes, target-percentile latency | Must be viewed alongside behavior; speed never trades off safety |
| **Operational efficiency** | Time to detect/fix defects, categorized support tickets | Affected by observability quality and ticket tagging practices |

A **North Star Metric**, KPI, or OKR can guide alignment, yet **there is no mandatory metric set for every Agile team**. A good metric serves a concrete decision, has consistent measurement, and reflects intended value.

### Critical challenge question for any metric

> "If this number goes up, what can we be sure actually improved? Is there any way it could go up while actual user experience or quality got worse?"

For instance, button clicks rise when the button fails repeatedly and users retry. Therefore inspect **task completion rate and retry counts**, not clicks alone.

## 5. Collecting Qualitative Feedback Methodically

Qualitative feedback should begin with **open questions and behavioral observation**, not persuading users to like a newly built feature.

### Collection approaches

| Approach | Appropriate when | What to control |
| --- | --- | --- |
| **Contextual interviews** | Understanding learning journeys, motivations, pain points, and user workarounds | Avoid leading questions and inaccurate recall |
| **Task-based usability tests** | Testing whether users can find and finish a new flow | Do not hint button locations; log stumbles |
| **Real-world usage observation** | Understanding devices, interruptions, network conditions, and edge cases | Require consent and limit observed data |
| **Open feedback forms** | Letting users describe issues at a convenient moment | Respondents are self-selected, not representative of everyone |
| **Support tickets / app reviews** | Spotting severe impacts and recurring defects | Users with issues appear disproportionately |
| **Diary studies** | Understanding behavior across multiple days and contexts | Prone to missing entries or self-reporting distortion |
| **Operations / support syncs** | Understanding system errors, support workflows, and recovery | Separate subjective impressions from incident traces |

### Examples of neutral interview questions

- "The last time you came back to an unfinished lesson, what did you do from start to finish?"
- "At which step did you have to pause or think?"
- "Where did you expect the 'Resume learning' button to take you?"
- "Could you show an example of when you couldn't find your lesson?"
- "When you saw this message, did you think your progress was saved or not?"
- "How did you handle that situation before the new feature existed?"

Avoid asking:

> "The new button is super convenient, isn't it?"

That **cues a positive response**. Similarly, do not ask "Would you like AI to automatically pick lessons for you?" and treat "yes" as proof of priority demand; test the **actual problem before proposed solutions**.

## 6. Recruiting Participants and Avoiding Sampling Bias

There is no single right interview sample size for every project. How many people to talk to depends on **user diversity, question type, risk, and whether new themes keep emerging**.

### Segments worth distinguishing

- New course starters vs. learners with long histories.
- Primarily mobile vs. desktop learners.
- Multi-device switchers vs. single-device learners.
- Learners on unstable networks or using assistive technologies.
- Frequent feature users vs. users who **saw it yet did not use it**.
- Users who hit errors/contacted support vs. users with no known issues.

Interviewing only five enthusiastic power users misses why **non-users** fail to find or trust the feature.

### Common biases

| Bias | Example | Risk mitigation |
| --- | --- | --- |
| **Self-selection** | Only frustrated users click "Send feedback" | Proactively reach out to silent/non-submitting users |
| **Selection / sampling bias** | Recruiting only internal desktop learners | Stratify samples across segments relevant to the decision |
| **Recall bias** | Asking users to recall details from a month ago | Observe tasks directly or ask about recent situations |
| **Leading questions** | "The new feature helps you a lot, right?" | Use neutral prompts and ask what they actually did |
| **Courtesy / social desirability** | Participants give positive replies to please researchers | Emphasize you aren't testing them; seek concrete actions |
| **Survivorship bias** | Analyzing only users who opened lessons successfully | Inspect users who missed the button, dropped mid-flow, or hit errors |

**Small qualitative research uncovers mechanisms and new questions**; it never permits generalizing: "5/8 people said it was hard to find, meaning 62.5% of all learners face this issue." Sample proportions **are not population estimates**.

## 7. Synthesizing Qualitative Feedback Into Actionable Evidence

Reading a few individual comments easily leads teams to prioritize the most emotional story. Instead, analyze **themes, context, evidence, and confidence**.

### Hypothetical data from eight observation sessions

| Observation ID | What happened during task | User interpretation | Question to verify |
| --- | --- | --- | --- |
| O1 | Missed the button while scrolling on mobile | "I thought resume was on the course page." | Is the button frequently overlooked on mobile? |
| O2 | Tapped button but opened an older lesson | "Maybe the system didn't save last time." | Data bug, "most recent" rule, or mismatched expectations? |
| O3 | No button shown because no course started yet | "Is the home page broken?" | Is the empty state clear enough? |
| O4 | Tapped twice because screen reacted slowly | "Didn't know if the button registered." | Are latency and status feedback issues? |
| O5 | Opened right lesson and resumed right away | "I don't have to hunt through the list anymore." | Under which conditions does the flow work well? |

These five rows are **illustrative note samples**, not representative of all eight users or all learners.

### Step-by-step synthesis

1. **Preserve minimal context:** User type, device, task, product version, and network conditions if relevant.
2. **Separate observation from interpretation:** "Tapped twice" is an observation; "because system is slow" is a hypothesis to check.
3. **Group into themes:** Discoverability, status comprehension, wrong data, latency, perceived value.
4. **Keep outliers and dissenting voices:** Error-free users reveal which conditions work well.
5. **Attach impact and certainty:** A data-leak bug has high severity even if mentioned by few.
6. **Propose next verification:** Events, logs, follow-up interviews, usability tests, or bug reproduction.

### Writing insights without exaggeration

Avoid writing:

> "Users hate the Resume learning button."

Write instead:

> "In trial sessions with mobile-first learners, several participants did not notice the button in its current position. We need to inspect exposure/click data by device and run task tests with a broader mobile sample."

Good insights include **evidence, applicable scope, and next questions**.

## 8. Designing Usage Data: Start From Meaningful Events

To see whether users follow the intended journey, teams must define **product events**. Do not log every click merely because an analytics tool lets you.

### Example events for "Resume learning"

| Illustrative event | When does it fire? | Useful properties if permitted | What to avoid |
| --- | --- | --- | --- |
| **resume_entry_visible** | Button/entry point is actually visible to an eligible user | Pseudonymous session ID, device class, UI version, timestamp | Firing when component mounts off-screen without visibility |
| **resume_entry_clicked** | User actively chooses "Resume learning" | Session ID, event ID, entry-point placement | Counting auto-triggers or retries as fresh user intent |
| **resume_open_succeeded** | Flow opened a valid lesson per defined success criteria | Session ID, time from action, content group if needed | Emitting "success" on HTTP 200 before lesson actually opens |
| **resume_open_failed** | Flow failed due to a defined error | Classified error type, version, session ID | Logging tokens, sensitive lesson content, or unnecessary PII |
| **resume_empty_state_seen** | Eligible learner loads page with no valid progress | Session/device ID, business state | Mixing no-data state with API failure |
| **lesson_learning_resumed** | User actively engages with the lesson after opening | Session ID, appropriate timestamp | Equating this with learning effectiveness or course completion |

**Event names are not Agile or Scrum standards**; these are examples for team alignment. Events must match real behavior and avoid ambiguous "success" labels.

### Event taxonomy needs stability

For each event, briefly document:

- Business meaning and **exact trigger point**.
- Permitted properties, data types, and value enums.
- How **a single action**, session, and user are identified within permitted measurement scope.
- Whether emitted client- or server-side; reliability under network drops or ad blockers.
- Schema version and compatibility rules.
- Cleaning, deduplication, timestamping, and ingestion latency rules.
- Decision owner when numbers diverge from expectations.

Well-defined events link quantitative tracking to **questions from interviews**, rather than generating hundreds of hard-to-explain charts.

## 9. Telemetry Reliability: Events Are Not Accurate Just Because Data Exists

An exact SQL count is still wrong if **event emission itself** is flawed.

### Common error sources

1. **Duplicates:** Client retries make one click appear twice.
2. **Dropped events:** Users lose connectivity, block trackers, or close tabs before events flush.
3. **Clock skew:** Device clocks drift; `event_time` differs from server receipt time.
4. **Identity fragmentation:** One user switches devices or changes accounts on one machine.
5. **Wrong semantics:** Code emits success when request starts, not when the lesson opens.
6. **Version drift:** Old and new app builds emit the same event name with different meanings.
7. **Scope contamination:** Mixing test traffic, bots, internal accounts, or ineligible users.
8. **Missing consent / legal basis:** Data collected violates privacy policies or user preferences.

### Event test matrix

| Scenario | What to verify |
| --- | --- |
| User clicks once | One logical action recorded, not doubled on retry |
| Click followed by network timeout | Client events may drop; never treat client metrics as complete truth |
| Button hidden on mobile | Do not fire false exposure; distinguish ineligible from UI bug |
| Client opens lesson then closes tab fast | Does success definition reflect actual task or just navigation? |
| A logs out, B logs in on same device | No session/ID bleed leaking data or distorting segments |
| New version released | Event schema stays compatible; dashboard meaning does not silently shift |
| User declines optional tracking | Choice respected; never bypass privacy controls |

A product change can look like it "suddenly boosted conversion" simply because **instrumentation was fixed**. Every analysis must account for release versions and tracking changes.

## 10. Funnels: From Seeing to Completing a Task

A **funnel** describes ordered steps in a journey and how many eligible users/sessions reach each step. To be useful, a funnel must specify:

- **Unit of analysis:** Unique users, sessions, or action attempts?
- **Entry criterion:** Who counts in the eligible group?
- **Completion window:** E.g., same session or within minutes of clicking?
- **Event order:** Must steps occur sequentially within the same session?
- **Repeat handling:** Is someone clicking three times counted once or three times?
- **Exclusions and limits:** Test accounts, consent, data errors, and ineligible groups.

### Hypothetical funnel by unique user

Suppose over one week the team records:

| Step | Unique learners | Rate vs. prior step | Rate vs. exposed users |
| --- | ---: | ---: | ---: |
| Eligible and actually saw button | 1,000 | — | 100% |
| Clicked button at least once | 260 | 26% | 26% |
| Opened valid right lesson in window | 208 | 80% | 20.8% |

Numbers are **illustrative examples, not real data**. Each person is counted at most once per step under the chosen convention.

- **Click-through rate (CTR) over exposure:** 260 / 1,000 = **26%**.
- **Post-click success rate:** 208 / 260 = **80%**.
- **Completion rate from exposure:** 208 / 1,000 = **20.8%**.

If 52 people clicked yet logged no success event, **you cannot conclude all 52 hit technical errors**. Some may be bugs, mid-flow exits, page navigation, or dropped events. Check error events, logs, success definitions, and specific session traces.

### A funnel diagram

~~~mermaid
flowchart TD
    A["1,000 learners saw button"] --> B["260 learners clicked (26%)"]
    B --> C["208 opened valid lesson (80% post-click)"]
    B --> D["52 without recorded success"]
    D --> E["Classify: errors / drop-off / missing data"]
    C --> F["Resumed studying? Measure outcomes too"]
~~~

**Funnels reveal where drop-off happens**, not why. Qualitative feedback helps investigate each drop-off point.

## 11. Choose Appropriate Denominators to Avoid False Conclusions

A figure like "200 users opened the lesson" sounds good or bad depending on the denominator:

- **200 / 1,000 eligible users** differs from **200 / 250 clickers**.
- Counting **attempts** differs from **unique users**.
- Counting **all learners** differs from **learners with existing progress**.
- Measuring **one session** differs from **seven days**.

### Metrics not to mix

| Metric | Suggested formula | Meaning |
| --- | --- | --- |
| **Exposure rate** | Eligible users seeing button / eligible users in scope | Does the UI actually reach those needing it? |
| **CTR** | Clickers / users who actually saw button | Is the entry point engaging? |
| **Task success after click** | Users opening right lesson / clickers | Does the post-click flow succeed? |
| **End-to-end conversion** | Users opening right lesson / eligible users who saw button | Does the whole flow reach immediate outcome? |
| **Error rate** | Failed requests / valid observed requests | Service reliability in scope, not directly % of users harmed |
| **Time to resume** | Time from clear start mark to successful lesson open | Time friction of task; inspect distribution |

If a group has **no prior progress**, do not put them into the denominator of a "resume prior lesson" funnel as failures. Build a separate funnel for **starting-study states**.

### When an illustrative query is needed

~~~sql
-- Conceptual SQL: each step counts distinct subjects in the same period;
-- must filter eligible users, enforce event sequence,
-- and apply time windows before using on a live dashboard.
SELECT event_name,
       COUNT(DISTINCT analytics_subject_id) AS distinct_subjects
FROM product_events
WHERE event_date BETWEEN DATE '2026-11-01' AND DATE '2026-11-07'
  AND event_name IN (
      'resume_entry_visible',
      'resume_entry_clicked',
      'resume_open_succeeded'
  )
GROUP BY event_name;
~~~

**Important limitation:** This query only counts each event separately; it is **not an ordered same-cohort funnel**. A real dashboard must join authorized sessions/subjects, deduplicate, enforce step order, and check time windows. Never divide three independent counts by each other and treat them as guaranteed conversion rates unless sets are properly nested.

## 12. Cohorts and Segmentation: Which Users Face Friction?

An overall rate can hide stark differences between groups. **Segmentation** slices data by meaningful attributes; a **cohort** typically groups users defined by a shared event or start time to track afterward.

### Example breakdown by device

Suppose for the same funnel and week:

| Device | Saw button | Clicked | Opened successfully | CTR | Success after click |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mobile | 650 | 130 | 91 | 20% | 70% |
| Desktop | 350 | 130 | 117 | 37.1% | 90% |
| **Total** | **1,000** | **260** | **208** | **26%** | **80%** |

These are **hypothetical numbers**. Signals to investigate:

- Mobile users click less; maybe the button is hard to spot, needs differ, or exposure firing is wrong.
- Among clickers, mobile opens lessons less reliably; maybe network issues, login sessions, rendering bugs, or content-type differences.
- Desktop may contain learners with different schedules or setups; **do not automatically blame everything on UI**.

### Cohort by first-use time

For example, learners who **first opened a lesson via "Resume learning" in week 1** are tracked for whether they return to study in subsequent days. To compare fairly:

1. Define clearly what "return" event means: login, lesson open, or meaningful study.
2. Use equal **observation windows** for cohorts old enough to observe.
3. Separate newcomers from long-term learners.
4. Check for concurrent campaigns, content updates, or schedule shifts.
5. Do not confuse **retention** with immediate post-release clicks.

### Avoid hyper-fragmented segmentation

Slicing simultaneously by device, region, course, version, account tier, signup week, and acquisition source can leave only a few users per cell. Percentages look dramatic yet **fluctuate wildly and risk re-identification**. Limit segments by question, sample adequacy, and privacy policy.

## 13. When Qualitative and Quantitative Point to the Same Problem

**Triangulation** cross-checks relatively independent sources to understand a phenomenon better—not averaging opinions with percentages.

### Example of converging signals

- **Interviews / observation:** Many mobile trial learners missed the button.
- **Usage data:** Mobile CTR is lower than desktop under verified identical exposure definitions.
- **Technical inspection:** On certain viewport heights, the button sits below the fold requiring scrolling.

Three sources **align with the hypothesis** that mobile discoverability has an issue. The team can test a more visible entry point while tracking task completion, errors, and accessibility.

### Synthesis matrix

| Qualitative theme | Quantitative signal | Technical / context check | Next decision |
| --- | --- | --- | --- |
| "Hard to see button" | Low mobile CTR in matching cohort | Screen placement, accuracy of exposure trigger | Usability test alternate layout and measure funnel |
| "Clicked but didn't enter lesson" | Higher post-click drop-off on mobile | API errors, sessions, weak networks, dropped events | Reproduce bug, add tests and policy-compliant telemetry |
| "Unsure if progress saved" | Many retry actions, low logged error rate | Save rules, status feedback, request retries | Clarify save status, test behavior, pilot copy |
| "Love the quick open" | Time-to-resume drops among users | Group may already know UI well | Check retention and gather feedback from new users |

The matrix separates **what was observed** from **causes still needing verification**.

## 14. When Sources Conflict: Do Not Pick Your Favorite Source

Two sources can disagree. Conflicts are valuable cues to examine **scope, sampling, measurement, and assumptions**.

### Case A: positive interviews, low funnel

Participants in usability tests praise the feature as easy to use, yet only 15% of eligible users click it in live production.

Possibilities:

- Interview sample consisted of highly motivated learners.
- Real users never noticed the button.
- Many did not need to resume right in that session.
- Exposure or click events were mislogged.
- Guided interviews hinted where to click.

**Action:** Audit events/eligibility, recruit non-users, observe unguided tasks, and analyze by context.

### Case B: metrics rise, negative feedback

Clicks rise alongside new tickets saying "opened the wrong lesson."

Possibilities:

- Repeated clicks from retries or confusion.
- Overall metric rose due to new users while one segment hit errors.
- Permissions or data regression occurred.
- Support tagged tickets more thoroughly, raising counts.

**Action:** Check quality guardrails immediately, verify data, segment by cohort, and reproduce the scenario. **Never use KPI gains to excuse safety bugs.**

### Case C: logged error counts rise after release

After adding monitoring, reported errors rise. That may reflect **better detection**, not necessarily worse software. Inspect severity, affected user share, measurement conditions, and before/after context.

### Questions to investigate contradictions

1. Are both sources referring to the **same user group and journey**?
2. Do collection timeframes match, or did releases/campaigns happen in between?
3. Are success, error, and exposure definitions consistent?
4. Who is excluded by consent, tracking blockers, or devices?
5. Is a severely impacted subgroup masked by overall averages?
6. Is there strong technical evidence confirming or refuting a hypothesis?

## 15. Avoid Confusing Correlation With Causation

After releasing "Resume learning," learner return rates rise. We **cannot immediately conclude** the new button caused the increase.

At the same time:

- A new semester started or exams approached.
- Marketing sent study-reminder campaigns.
- Course content changed or more engaging lessons launched.
- New user signups surged, shifting cohort composition.
- Another feature released concurrently.
- Tracking or the "return" definition changed.

### Three statement levels

| Level | Appropriate phrasing | What must not be claimed |
| --- | --- | --- |
| **Descriptive** | "Return rate in the observed group increased post-release." | Do not claim the feature caused it |
| **Hypothesis** | "The new button may reduce friction and contribute to higher returns." | Do not present as proven causality |
| **Stronger causal evidence** | "In a valid split experiment, the new variant produced a difference on the defined metric." | Do not extrapolate beyond tested audience, timeframe, or conditions |

Even experiments have limits on sample size, execution, duration, privacy, and spillover between groups. **The clearer the method, the more trustworthy its conclusion boundaries.**

### Group-mix effects

An aggregate metric can rise simply because mobile/desktop proportions shifted while neither group improved individually. This risk is often discussed under **Simpson's paradox**. Always check cohorts and mix ratios before concluding causality.

## 16. Turning Evidence Into Hypotheses and Decisions

Collecting data is not the end goal. Value comes from deciding **whether to learn more, fix defects, adapt the product, or keep investing**.

### Testable hypothesis template

> **Because** [contextual qualitative observation] and [reliable usage signal] suggest [problem], **we believe** [specific change] can help [user group] achieve [outcome]. **We will verify via** [tasks, metrics, cohorts, timeframe], **while protecting** [quality and privacy guardrails].

**Example:**

> "Because mobile learners in observations struggled to locate the entry point and mobile CTR was lower in the same period, we hypothesize moving the 'Resume learning' button to a clearer spot will raise mobile flow completion. We will test with an appropriate cohort, measuring right-lesson open rate and completion time without increasing permission errors, crashes, or accessibility barriers."

### Prioritizing by value and risk

| Finding | Action to consider | Reason |
| --- | --- | --- |
| Account data leaked or misread | **Immediate safety response per severity** | Do not wait for full interview samples or CTR experiments |
| Many users miss the button | Pilot improved discoverability | Experience friction and funnel signals align |
| One person proposes a complex AI recommender | Research real need before building | Single idea does not prove value |
| High post-click drop-off with zero error telemetry | Fix measurement and reproduce journey | Lack data to choose the right fix |
| Finding time drops without increasing errors | Continue monitoring and consider expansion | Promising signal; check cohorts and longer outcomes |

No prioritization scoring formula replaces **risk judgment, obligations, and product goals**.

## 17. Designing Product Experiments Responsibly

Not every hypothesis needs an A/B test. Options include:

- **Task-based usability testing:** When unsure if users understand the design.
- **Small-group prototype testing:** When picking copy or layout before full build.
- **A/B test or randomized experiment:** When estimating impact between two variants where grouping and measurement are reliable.
- **Staged rollout:** When controlling risk and observing an Increment already meeting quality standards.
- **Contextual before/after observation:** When randomization is infeasible yet signals are useful; keep causal claims modest.
- **Deep debugging with affected users:** When safety risks or complex causes need reproduction.

### Seven elements of an experiment

1. **Hypothesis and audience:** E.g., eligible mobile learners seeing "Resume learning."
2. **Single intervention where feasible:** Change button position without simultaneously changing recommendation logic and tracking.
3. **Primary metric:** E.g., rate of opening the right lesson among exposed users within an agreed window.
4. **Guardrails:** Permission errors, progress loss, latency, crashes, accessibility, negative feedback.
5. **Grouping design:** If randomized, keep assignment sticky at the appropriate entity level so one person does not see conflicting variants.
6. **Duration and sample size:** Plan observation upfront, considering study-schedule cycles and statistical reliability.
7. **Decision points:** Continue, roll back, adjust, expand, or gather more evidence.

### Do not experiment by deliberately causing harm

Never leave one group of users with **exposed data, missing permission checks, or lost progress** just to measure growth. Every variant must meet quality standards and mandatory obligations. Data collection must also follow privacy, consent, and organizational policies.

### When results are unclear

If an experiment shows no strong difference, never say "the two variants are definitely identical." Effect size may be small, sample insufficient, measurement noisy, duration short, or hypothesis wrong. State **uncertainty and conclusion limits** clearly.

## 18. Feedback and Release: Distinguish Increment, Release, and Outcome

In Scrum, an **Increment** is a concrete stepping stone toward the Product Goal, additive to prior Increments, usable, and meeting the **Definition of Done**. One Sprint can produce **multiple Increments**. An Increment can be delivered to stakeholders **before the Sprint ends**; Sprint Review is not a mandatory release gate.

### Four non-synonymous states

| State | Meaning | What cannot yet be inferred |
| --- | --- | --- |
| **Code merged** | Change sits in the integrated codebase | Not enough to call Done or valuable |
| **Increment meets DoD** | Usable product slice verified against shared quality standards | Does not mean all users have it enabled |
| **Released** | Target users can use it per release scope and policy | Does not by itself prove the need is solved |
| **Outcome achieved** | Evidence users receive desired results per defined measurement | Does not prove every hypothesis or long-term impact |

### Feedback cycle per slice

~~~mermaid
flowchart LR
    A["User story + hypothesis"] --> B["Increment meets DoD"]
    B --> C["Release per policy"]
    C --> D["Monitor behavior + quality"]
    D --> E["Interviews / observation / support"]
    E --> F["Cross-check & decide"]
    F --> G["Adapt Product Backlog"]
    G --> A
~~~

**You do not need to wait until the end of the Sprint to gather feedback.** Yet "releasing early to learn" never justifies bypassing safety checks or DoD conditions.

### Before expanding a release

The team must know:

- Does the feature work properly and meet DoD?
- Are tracked events verified, privacy-compliant, and free of data leaks?
- Are stop criteria, monitoring, and recovery plans ready for failures?
- Are user feedback channels clear without causing needless disruption?
- Which goals and guardrails must be checked before expanding scope?

## 19. Privacy and Ethics When Collecting Feedback

**Usage data and interviews involve human beings**, so minimal requirements include purpose transparency, proportional collection, and protecting participant rights.

### Principles under applicable policies and laws

1. **Clear purpose:** Which data answers which product question?
2. **Minimization:** Avoid logging learner names, emails, lesson content, tokens, or sensitive data needlessly.
3. **Proper processing basis / consent:** Respect user choices and applicable obligations; never bypass controls.
4. **Access restriction:** Analysts view only authorized data, preferring aggregated or properly pseudonymized datasets.
5. **Retention limits:** Maintain policies to retain, delete, export, or withdraw data per obligations.
6. **Purpose limitation:** Never use learning telemetry to surveil learners or staff outside disclosed scope.
7. **Respect in research:** Never coerce participants; protect identities and strip identifying quotes from open reports.
8. **Small-cell risk awareness:** Overly granular segments can identify a learner even without names.

### Illustrative minimal event payload

~~~json
{
  "event_name": "resume_open_succeeded",
  "event_id": "evt-example-007",
  "occurred_at": "2026-11-23T09:30:00Z",
  "analytics_subject_id": "pseudonymous-id",
  "device_class": "mobile",
  "app_version": "example-version"
}
~~~

This is a **structural illustration**, not a rule to collect every field in every case. A pseudonymous ID **can still be personal data** if linkable or trackable; protect it and collect only with valid basis. Never turn this example into permission to bypass consent or security controls.

### What to avoid in interviews?

- Capturing or sharing screens with real learner info without authorization and proper safeguards.
- Recording sensitive details unrelated to research questions.
- Putting an identifiable complaint onto broadly shared slides.
- Mixing research data with undisclosed disciplinary or individual performance reviews.

## 20. Distinguishing Product Data From Quality and Workflow Signals

In Agile, Kanban, and XP, teams use many data types to improve, yet must know **what each measures**.

| Data | Helps decide what? | Cannot conclude alone |
| --- | --- | --- |
| **Product usage:** exposure, clicks, success, cohorts | Is anyone using and completing the flow? | Why they use it, or whether learning improved |
| **Qualitative feedback:** observations, interviews, support | What problems, expectations, and friction exist? | What percentage of the population shares them |
| **Flow metrics:** WIP, throughput, cycle time, work item age | How are delivery speed and queues performing? | User value or product quality |
| **Technical quality:** tests, incidents, errors, latency | Is software accurate, safe, and stable? | Whether all user needs are met |
| **Business / outcomes:** study return, retention, task completion | How are longer-term results trending? | That a single change caused it without verification |

For example, reducing **cycle time** helps teams test hypotheses sooner. Yet a fast delivery cycle does not prove **CTR or task success** will rise, nor excuse cutting testing.

### Data must inform decisions, not individual surveillance

A dashboard ranking PR counts or interviews per team member drives people to optimize counts instead of learning. Measure the **value-creation system** and use results to remove impediments, not to blame people.

## 21. Complete Scenario: Two Release Cycles of "Resume Learning"

### 21.1. Initial context

A Scrum Team has the Product Goal:

> "Learners study continuously across devices without losing confirmed progress."

The team completes the first Increment to **reopen the most recent lesson**; relevant permission checks and DoD standards are verified for release scope. The Product Owner wants to know **whether users find and trust the feature** before expanding to video sync.

### 21.2. Learning plan

| Question | Qualitative evidence | Quantitative evidence | Guardrails |
| --- | --- | --- | --- |
| Do learners see the button? | Unguided task observation on mobile/desktop | Exposure, CTR by device and eligible group | Button blocks no other actions; accessibility |
| Does clicking open the right lesson? | Error observation, interviewing failed cases | Success after click, error rate, time to lesson | Correct account permissions and data |
| Do users understand save status? | Ask expectations, observe network-error retries | Retry rate, save errors, unconfirmed state | No false save-success notifications |
| Does the feature help resume study? | Post-task interviews, study diaries | Study-return cohorts and lesson-finding time | No spike in incidents, support, or crashes |

### 21.3. Hypothetical Cycle 1 results

Over one week, the funnel of **1,000 eligible learners who saw the button**:

- 260 learners clicked (26%).
- 208 opened the right lesson (80% of clickers).
- Mobile had 20% CTR; desktop 37.1%.
- In observed sessions, mobile learners scrolled past the button without noticing it.
- A few tapped multiple times due to missing loading indicators.

Numbers are **hypothetical for learning**, establishing neither statistical impact nor causation. The team still needs to check:

1. Did exposure events really fire only when the button was visible, or upon component render?
2. Were success events dropped on weak networks or old clients?
3. Did both device groups have similar learner profiles and needs?
4. Were there mobile-specific API/latency bugs?
5. Did observation sessions over-recruit brand-new learners?

### 21.4. Synthesis and decision

The team forms a hypothesis:

> "Entry-point discoverability and post-click feedback signals on mobile may be creating friction."

They do **not** rush to build an AI lesson recommender because one person suggested it. The Product Owner prioritizes two small items:

- Test a clearer button placement with the same business logic, verifying accessibility.
- Add clear loading feedback, ensuring no dangerous duplicate clicks/writes occur.

Developers ensure each change meets DoD; the team applies tests, CI, and appropriate release conditions.

### 21.5. Hypothetical Cycle 2

After the update, mobile exposure-to-success rises during the observed period. However, in the same period the system also fixed a tracking bug and launched a study-reminder campaign.

**Responsible conclusion:**

> "There are positive signals for mobile users completing the journey, and new task observations show they find the button more easily. Because instrumentation changed during the same period, we cannot attribute the entire metric shift to button placement. We will keep verifying across consistent cohorts and windows while monitoring permission and progress errors."

### 21.6. Learning from a dissenting piece of feedback

One learner notes: "Great button, but it opens the wrong video timestamp." This may be a **timestamp-sync need** distinct from opening the right lesson. The team:

1. Logs context and video-usage frequency in the sample.
2. Checks events and behavior by content type within authorized scope.
3. Clarifies the definition of "resume" with the Product Owner and learners.
4. Tests a well-scoped video slice if evidence and value support it.
5. Does not label the initial feature a total failure when it met its committed scope.

New feedback is **input to the Product Backlog**, not automatically an interruption injected into the active Sprint.

## 22. Bringing Evidence Into Agile Feedback Loops

### Sprint Review

Sprint Review is the Scrum Team and stakeholders' opportunity to **inspect Sprint outcomes and adapt next direction**. A useful Review can present:

1. **Sprint Goal**, Increments meeting DoD, and scope boundaries delivered.
2. Release state: released to whom, what remains unreleased, and why.
3. **Usage data** with exact denominators, timeframes, segments, and tracking caveats.
4. Contextual **qualitative feedback**, including dissenting views or critical issues.
5. Remaining quality risks and uncertainties.
6. Product Backlog options to prioritize or validate next.

Review is not just KPI reporting or demo sign-off. **The Product Backlog may be adapted based on what was learned.**

### Refinement and Sprint Planning

- Data clarifies **problems**, not just lists of requested features.
- Qualitative feedback supplies **examples, edge cases, and acceptance criteria**.
- Developers assess capacity, dependencies, DoD, and instrumentation risks.
- The Scrum Team defines a **valuable Sprint Goal** and selects items that can yield usable Increments.

### Sprint Retrospective

If the team collects lots of data yet decides slowly or distrusts dashboards, the Retrospective can examine:

- When did events lose clarity or tracking break?
- Does user feedback reach the right decision-makers?
- Are there too many meetings without changing the Product Backlog?
- Can we shorten time from finding → hypothesis → experiment → learning?
- Were quality or privacy traded off for fast numbers?

### Kanban and continuous flow

A team managing requests continuously can still run suitable feedback loops: pulling work by demand, tracking WIP and cycle time, inspecting product data, and testing small changes. No need to invent fake Sprints if operational context does not fit; **goals, accountability, and quality control** remain essential.

## 23. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| **Listening only to the loudest voice** | Sample skews; wrong needs prioritized | Proactively recruit silent users and inspect usage data |
| **Looking only at CTR or clicks** | Optimizes repeated clicking, not success | Measure task success, errors, and relevant outcomes |
| **Turning 5 users' quotes into population rates** | Invalid extrapolation | State study scope; use qualitative to form hypotheses |
| **Using totals without denominators** | Cannot evaluate conversion | Define eligible, exposed, click, success in same cohort |
| **Mixing users, sessions, and attempts** | Wrong rates or inconsistent comparisons | Define analysis unit and deduplication clearly |
| **Skipping event instrumentation checks** | Pretty dashboards failing to reflect real behavior | Test events, schemas, client/server, versions, missing data |
| **Calling correlation causation** | Investing in wrong solutions | Account for confounders, cohorts, experiments where fit |
| **Ignoring non-users** | Learning only from successful users | Study non-users and drop-offs per policy |
| **Segmenting down to tiny groups** | Wild swings and re-identification risks | Limit segments, protect privacy, state sample sizes |
| **Changing product and events together, then comparing directly** | Unclear what caused the shift | Log releases and schema changes; check baselines and measurement |
| **Collecting every possible datum** | Raises privacy risk, cost, and noise | Collect only data serving grounded decisions |
| **Interviewing with leading questions** | Users please researchers | Use real tasks, neutral questions, and observation |
| **Ignoring severe bugs because KPIs rose** | Harms data integrity and trust | Quality guardrails, incident handling, mandatory DoD |
| **Treating Sprint Review as release gate** | Unnecessarily delays feedback | Deliver Done Increments when release conditions allow |
| **Treating release as proof of outcome** | Claims unverified value | Track usage, tasks, and outcomes over suitable periods |
| **Running A/B without pre-defining metrics/groups** | Cherry-picking good numbers after peeking | Document plan, assignment, metrics, and guardrails upfront |
| **Experimenting when a variant carries safety risk** | Deliberate harm possible | Test only options meeting quality standards and obligations |
| **Having dashboards without decisions** | Measurement cost without learning | Tie each analysis to a question, decision-maker, and action |

## 24. Practical Workflow From Finding to Decision

Teams can apply this cycle without heavy ceremony:

### Step 1 — Identify the decision needing support

E.g., "Should we prioritize improving the 'Resume learning' button position on mobile over video-timestamp sync right now?"

### Step 2 — Record what is known and unknown

State Product Goal, desired value, existing feedback, recorded events, risks, and assumptions. **Separate observations from explanations.**

### Step 3 — Pick two complementary evidence sources

E.g., device-segmented funnel data and unguided usability tests with mobile users; add technical checks on exposure tracking if dashboards look suspect.

### Step 4 — Verify data quality and legality

Define denominators, timeframes, events, consent/basis, identifiers, and missing-data groups. Never analyze flawed numbers merely because a dashboard exists.

### Step 5 — Synthesize insights and confidence

Write one sentence on **what was seen**, one on **possible causes**, and one on **what still needs verification**.

### Step 6 — Choose a small, safe intervention

Fix critical defects backed by evidence, or test a new design within safe bounds protecting DoD and guardrails.

### Step 7 — Measure and observe post-change

Monitor task success, incidents, user feedback, and concurrent changes. Never claim causality beyond the evidence.

### Step 8 — Decide and update the backlog

Keep, expand, adjust, roll back, or research further. Assign an owner and re-check date. Results must enter the **Product Backlog/roadmap by value**, not stay buried in a slide deck.

## 25. Evidence Synthesis Sheet Template

~~~text
PROBLEM / DECISION QUESTION:
  Who faces what problem? What product decision is needed?

HYPOTHESIS:
  Which change is expected to produce what outcome, and why?

QUALITATIVE:
  Source and recruitment method:
  Direct observations:
  Privacy-sanitized quotes:
  Dissenting cases:
  Sample limitations:

QUANTITATIVE:
  Events and definitions:
  Audience / denominator / timeframe / cohort:
  Results and segment distribution:
  Data quality checks:
  Confounders / unknowns:

SAFETY AND QUALITY:
  Definition of Done and release conditions:
  Quality, privacy, and data guardrails:
  Remaining risks and authorized owner:

CONCLUSION:
  What was observed:
  Degree to which hypothesis is supported:
  What cannot yet be concluded:
  Next action / experiment:
  Decision-maker / review checkpoint:
~~~

This template is a **thinking tool**, not a requirement to create separate files for every small change. Details can live inside a user story, research note, verified dashboard, or brief decision log.

## 26. Practice Exercises

### Exercise 1 — Classify evidence sources

A team has these inputs:

1. Six learners in trials say the button is hard to find.
2. Dashboard shows 260 of 1,000 learners who saw the button clicked it.
3. Integration test finds the API can return another account's data.
4. 30 support tickets this month mention "Resume learning."
5. One learner is observed tapping three times while loading.
6. One cohort shows higher 7-day study return than the prior cohort.

**Task:** Classify as qualitative, quantitative, technical quality, or outcome; explain what cannot yet be concluded from each source.

**Hint:** Permission test is technical defect evidence; 30 tickets do not equal 30 unique users if one person submits multiple times.

### Exercise 2 — Design neutral interviews

The Product Owner asks: "Why do learners dislike the new button?"

**Task:** Rewrite into at least five non-leading questions and one real-world observation task; state which user groups to recruit to avoid hearing only from active power users.

**Hint:** Ask about the last time they needed to find a lesson and observe how they do it before introducing solutions.

### Exercise 3 — Compute funnel with right denominators

One week has **1,000 unique learners who saw the button**, **260 clickers**, and **208 opening the right lesson**. Mobile: 650 saw, 130 clicked, 91 succeeded; Desktop: 350 saw, 130 clicked, 117 succeeded.

**Task:** Calculate overall CTR, overall post-click success, overall exposure-to-success, mobile/desktop CTR, and per-group post-click success. Propose two hypotheses to verify.

**Hint:** Totals are **26%, 80%, 20.8%**; mobile **20% CTR, 70% post-click**; desktop **approx. 37.1% CTR, 90% post-click**. Rates do not prove device caused the difference.

### Exercise 4 — Spot flaws in event design

A developer emits **resume_open_succeeded** on button click, **resume_entry_visible** when the component renders off-screen, and fires each click twice on weak networks.

**Task:** Identify dashboard distortions that may arise, redesign trigger timing for all three events, and choose pre-release instrumentation tests.

**Hint:** Success needs an outcome definition, exposure requires visibility per measurement rules, and retries must not create new intent.

### Exercise 5 — Read two conflicting sources

Eight usability participants rate the feature clear, yet live data shows low conversion from exposure and high mobile error rates.

**Task:** List four hypothetical causes (including at least one sampling issue and one tracking issue), plus an evidence plan to verify each cause.

**Hint:** Do not pick your favorite source; inspect context, denominators, event order, and device differences.

### Exercise 6 — Distinguish retention from clicks

A team claims: "Rising 'Resume learning' clicks prove learner retention increased."

**Task:** Explain what is wrong and design a cohort metric for **actually returning to study after seven days**, covering cohort entry, eligible behavior, observation window, exclusions, and at least two confounders.

**Hint:** Users can click repeatedly without returning to study; cohorts need enough elapsed time to observe.

### Exercise 7 — Prioritize between two insights

Insight A: Feedback says the button is slightly hard to find, with no known critical defects. Insight B: A test confirms progress can be misread when switching accounts on the same device.

**Task:** Determine action order, explain the role of risk guardrails, DoD, and decision authority—never using CTR to mask data bugs.

### Exercise 8 — Plan an A/B test

The team wants to compare current button placement against a more prominent one. **Task:** Specify hypothesis, eligible cohort, randomization unit, primary metric, two guardrails, data requirements, result review timing, and safety stop criteria.

**Hint:** Do not change tracking and lesson-selection logic simultaneously; evaluate accessibility in both variants.

### Exercise 9 — Write a Sprint Review update

An Increment met DoD and was released to a learner group. There are 1,000 exposures, 260 clicks, and 208 successes; a small observation group noted mobile placement issues; return-to-study cohort has not finished its window.

**Task:** Write a 150–200 word update distinguishing **delivered**, **observed**, **understood**, **inconclusive**, and **next actions**.

### Exercise 10 — Protect privacy

The team wants to attach email, course title, full error payload, and session ID to every event for deeper analysis.

**Task:** Raise questions on purpose, data minimization, processing basis, access rights, retention, identifiability, and alternatives using aggregated or controlled pseudonymous data.

### Exercise 11 — Evaluate a confounded before/after

Post-release, the rate of opening lessons from the button rises. In the same week, the team fixed instrumentation and sent study-reminder notifications.

**Task:** Write a responsible conclusion stating why causality cannot be assigned to the release, how to isolate cohorts, and next research steps.

### Exercise 12 — Design a team feedback loop

A team builds features in Sprints while handling ongoing support bugs. **Task:** Design cadences for usage-data observation, qualitative synthesis, urgent bug handling, Sprint Review, and Retrospective. Identify decision-makers and where evidence lives without adding useless meetings.

## 27. Checklist Before Deciding Based on Feedback

- [ ] Described the **user problem and decision needing support**, rather than picking an arbitrary available metric?
- [ ] Product Goal or service goal and desired outcome are clear?
- [ ] Distinguished data on **output, exposure, engagement, task completion, outcome, and guardrails**?
- [ ] Qualitative feedback records source, context, recruitment method, and sample limits?
- [ ] Research questions are neutral and observe behavior rather than only asking opinions?
- [ ] Non-users and mid-flow dropouts are considered?
- [ ] Events have clear semantics, accurate triggers, and managed schemas?
- [ ] Denominators, counting units, measurement windows, and eligibility criteria are agreed?
- [ ] Checked for dropped events, duplicates, version drift, devices, and authorized identifiers?
- [ ] Funnels share the same cohort, sequence, and timeframe?
- [ ] Segments are purposeful, adequately sized, and avoid re-identification risks?
- [ ] Cross-checked qualitative observations against usage and technical verification?
- [ ] Source conflicts investigated rather than dismissed when opposing expectations?
- [ ] Causal claims match evidence strength, never turning correlation into causation?
- [ ] Concurrent shifts like campaigns, tracking fixes, and user-mix changes recorded?
- [ ] Appropriate guardrails for **access control, data, errors, performance, accessibility** in place?
- [ ] Increments called Done only when **Definition of Done** is met?
- [ ] Releases have safety conditions, monitoring, and incident response plans?
- [ ] Data collection, retention, and use match purpose, legal basis, and privacy?
- [ ] Feedback translated into concrete **hypotheses, experiments, or backlog decisions**?
- [ ] Authorized decision-maker and review checkpoint assigned?
- [ ] Evaluating **real-world impact** rather than just nice-looking dashboards?

Checklists support **responsible learning**, not forcing every story to generate another report. Small teams can start with a few vital signals, provided they suffice for safe decisions and prevent self-deception with numbers.

## 28. Summary

- **Qualitative feedback** uncovers experiences, motivations, and possible mechanisms behind problems; **usage data** reveals scale, distribution, and trends of recorded behavior. Both carry biases and limitations.
- **Start from the Product Goal, needs, and hypotheses** before choosing interview questions, event tracking, and metrics. Never optimize clicks if users need to open the right lesson or study continuously.
- **Funnels need clear denominators and definitions**; cohorts and segmentation expose differences without proving causality on their own. Audit instrumentation before trusting charts.
- **Triangulate evidence**: cross-check observation, usage data, and technical checks; when sources conflict, investigate samples, context, missing data, and concurrent changes.
- **Experiments require hypotheses, primary metrics, guardrails, and conclusion limits**. Never deliberately cause harm or drop data safeguards for statistics.
- **Increment, release, and outcome are three distinct states**. Scrum allows delivering Done Increments before Sprint Review; real value must be observed and learned post-release.
- **Privacy is a condition of trustworthy measurement**, not an afterthought. Collect just enough for the question, govern access, retention, and responsible use.
- **Data only has value when it changes decisions**: fixing bugs, adapting the Product Backlog, experimenting, expanding, or stopping an ineffective direction.

When someone says **"This feature is used a lot so it must be a success,"** ask: **"Who is using it, what job are they completing, which groups struggle, what do they say about the experience, and what evidence suffices to decide the next step?"**
