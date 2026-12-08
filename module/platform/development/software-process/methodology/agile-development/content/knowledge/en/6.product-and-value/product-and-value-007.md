# Gathering Feedback from Live Usage and User Testing

## 1. Why Real-World Feedback Determines Product Value

In Agile software development, **shipping a feature** is an important step, yet insufficient to claim **value was created**. A team can fulfill user stories, pass technical tests, and deploy cleanly while users still fail to find what they need or struggle to operate the product.

For example, an online learning platform offers course search by topic. The task board shows the feature complete and stable. After launch, however, most learners scan search results without opening a single course. This sparks multiple hypotheses: irrelevant results, confusing course titles, ineffective filters, awkward mobile UI, or learners merely browsing casually.

**Feedback from live usage** reveals what happens when the product operates in real contexts. **User testing** allows closer observation and verification of why users struggle, whether an idea makes sense, and whether a change is worth shipping.

These two information sources reinforce rather than replace each other:

- **Behavioral data** excels at answering **"What happens, where, and how often?"**
- **User observation and interviews** uncover **"What are users trying to do, how do they interpret the UI, and why do they act that way?"**
- **Structured experiments** help answer **"Does the proposed solution produce a reliable difference?"** depending on method and data quality.

This topic belongs to the **Product and Value** group in the **AGILE_DEVELOPMENT** module. Early feedback supplies inputs for the product backlog, user stories, product increments, and collaboration adjustments in Scrum, Kanban, or XP.

## 2. Distinguishing Feedback Sources

"User feedback" is more than a star-rating popup or a feature-request meeting. Different observation methods carry distinct strengths and limitations.

| Source / method | What does it capture? | Questions it answers well | Key limitations |
| --- | --- | --- | --- |
| **Product analytics** (usage data) | Page views, searches, errors, task completions, return visits | What are users doing, and where do journeys drop off? | Rarely explains precisely *why* |
| **Voluntary feedback** | Reviews, feedback forms, support tickets | Which issues motivate users to speak up? | Biased toward vocal or frustrated users |
| **User interviews** | Goals, context, motivations, pain points, user vocabulary | What job are users genuinely trying to get done? | Recounted memories can diverge from real behavior |
| **Usability testing** | Participants performing specific tasks on live UI or mockups | Is a button easy to find, where do users stall, what misunderstandings occur? | Small samples reveal problems; they do not estimate population rates |
| **Randomized A/B testing** | Outcomes of two or more variants across comparable groups | Does a change causally shift a defined metric? | Requires proper design, sample size, duration, and bias controls |
| **Beta / limited release** | Behavior, incidents, and comments from selected users | Does the increment work in near-real contexts? | Beta users may differ from the broader user population |
| **Operations / support review** | Recurring hurdles, incidents, edge cases | Which issues do not surface clearly in primary UI telemetry? | Observed secondhand; validate directly with users when possible |

**Distinguish "what users say they will do" from "what they actually do."** For instance, 80% of survey respondents may praise a save-course feature while only a small fraction use it post-launch. Neither dataset is necessarily "wrong"; they measure different things.

A strong practice is **triangulating multiple sources of evidence**. Analytics pinpoints where friction occurs; test sessions uncover plausible causes; small changes and post-release tracking test the hypothesis.

## 3. Start from Learning Questions, Not Tools

Before instrumenting analytics tools or booking interviews, define what is unknown and what decision needs making.

Suppose the team notices low course enrollment after search:

1. **Observation:** Many users view search results, yet few proceed to course detail pages.
2. **Question:** Are results irrelevant, are card details confusing, or do users lack intent to enroll?
3. **Hypothesis:** Unclear difficulty levels and learning goals make learners hesitant to open courses.
4. **Signals to watch:** Click-through rate from search results to detail pages; accuracy picking a fitting course in a test task; explanations as learners weigh choices.
5. **Planned decision:** If course info is unclear, improve course cards first; if result relevance is poor, address search ranking first.

Good questions tie straight to **product decisions**. "Do users like the interface?" is broad and invites subjective opinions. "Can Java beginners tell which course in search results matches their skill level?" is specific and observable.

### Separating Output from Outcome

| Category | Example | Does it prove value yet? |
| --- | --- | --- |
| **Output** | Launch difficulty-level filter | No; proves capability exists |
| **Usage behavior** | Learners apply the filter and open matching courses | Provides initial signal |
| **User outcome** | Learners pick suitable courses faster and drop off less | Closer to value goal |
| **Long-term impact** | Learners sustain study and build skills more effectively | Requires more time and suitable metrics |

Avoid convenient metrics detached from core value. Rising click counts might happen simply because the UI forces extra clicks. Longer time on page can indicate engagement or confusion.

## 4. The Feedback Collection and Product Improvement Loop

An Agile team can run a tight learning loop tied to incremental delivery:

~~~mermaid
flowchart TD
    A["Define need and learning question"]
    B["Select signals, method, and audience"]
    C["Gather usage data / observe tests"]
    D["Analyze, triangulate, and interpret"]
    E["Decide and adapt product backlog"]
    F["Deliver small change, verify quality"]
    A --> B --> C --> D --> E --> F --> C
    D -->|"Insufficient evidence"| B
~~~

This is a **learning loop**, not a one-time sequence. It cycles from clarifying problems before coding, through prototype tests, to post-release outcome measurement.

To make each cycle count, document:

- **Decision to inform:** Fix search results, add filters, or keep as-is?
- **Current evidence:** Which usage events, error logs, tests, or interviews?
- **Uncertainties:** Sample size, user mix, confounders, or missing data?
- **Next action:** Test a prototype, adjust a feature slice, sample another segment, or drop the idea?
- **Review checkpoint:** When and by what signals will the decision be re-evaluated?

## 5. Purposeful Measurement of Live Usage Behavior

### 5.1. Designing Events Along the User Journey

On an online learning platform, suppose the team wants to understand the journey from search to enrollment. A minimal event set might be agreed:

| Illustrative event | When recorded? | Useful analysis properties |
| --- | --- | --- |
| **course_search_submitted** | Learner runs a search | Filter type, results present/empty |
| **course_result_viewed** | Search results render successfully | Result count, device type |
| **course_detail_opened** | Course detail page opens | Result rank, device type |
| **enrollment_started** | Enrollment flow begins | Course type, entry point |
| **enrollment_completed** | System confirms successful enrollment | Course type, UI version |
| **enrollment_failed** | Enrollment fails | Standardized error code, failure step |

Name events consistently and define **trigger conditions**. For example, *enrollment_completed* should fire only once the system confirms success; clicking an "Enroll" button is not completed enrollment.

Clarify how "one user," "one session," and "one task attempt" differ. Clicking a button three times does not automatically mean three people or three enrollments.

Never send sensitive personal data into analytics events unnecessarily. Avoid logging passwords, private message text, payment details, sensitive learning records, or unnecessary direct identifiers in analytics logs. Use error codes, device categories, and permitted attributes; enforce applicable privacy, consent, and retention policies.

### 5.2. Verify Data Quality Before Analyzing

A polished dashboard does not guarantee accurate numbers. Verify:

1. Do events fire at the **right moment**, and could retries or re-renders fire them twice?
2. Are failure paths, network drops, and mid-flow exits captured?
3. Are identifiers reliable enough to stitch steps validly without double-counting users?
4. Do web, mobile, and staging environments follow identical conventions?
5. Do tracking blockers or opted-out users leave only a subset of the population visible?
6. Did event names or trigger rules change between comparison periods?

Without these checks, teams mistake **tracking bugs** for **product problems**. For example, a sudden drop in enrollments post-release might mean a broken enroll button—or simply that the confirmation event stopped firing.

### 5.3. Reading a Conversion Funnel

Suppose across a defined user cohort and timeframe, illustrative data shows:

| Journey step | Unique users reaching step | Step-over-step rate | Share of 1,000 result viewers |
| --- | ---: | ---: | ---: |
| Viewed search results | 1,000 | — | 100% |
| Opened course detail | 300 | 30% | 30% |
| Started enrollment | 210 | 70% | 21% |
| Completed enrollment | 180 | About 85.7% | 18% |

These numbers are **hypothetical examples**. The table depicts a sequential unique-user funnel: anyone reaching a later step also completed prior steps within the measurement scope, counted once per step.

Here, the lowest progression occurs at **viewing results → opening details**. This is an **investigation point**, not yet proof that course card design is at fault. Learners might already see what they needed on the list, or merely be browsing.

Check **meaningful segments**: new vs. returning users, mobile vs. desktop, beginner vs. advanced programming seekers. Never split so finely that sample counts become unstable or risk identifying individuals.

### 5.4. Interpret Numbers in Context

When comparing before and after a change, inspect outside factors: marketing campaigns, exam seasons, pricing shifts, system stability, mobile traffic share, or acquisition mix. **Metric increases post-release do not automatically prove the change caused them.**

Tag data with timestamps, feature versions, exposed cohorts, and metric definitions. Rare yet severe harms—data loss, duplicate orders, locked access, or payment failures—must never be ignored just because overall funnel conversion rose.

## 6. User Usability Testing

Usability testing means **observing participants perform representative tasks on a product, mockup, or test build** to see what is intuitive, confusing, or blocking goal completion.

It differs from asking "Do you like this design?" Participants may say they like a layout while failing to locate an essential button. Watching real actions reveals that gap.

### 6.1. Preparing a Test Session

**Step 1 — Define the research question.** Example: Can newcomers pick a level-appropriate Java course from search results?

**Step 2 — Recruit fitting participants.** If the product targets coding beginners, do not test solely with engineers on the dev team. Account for devices, experience, accessibility needs, and real usage context.

**Step 3 — Prepare the environment.** Use a stable prototype or build, test accounts, non-sensitive data, reliable connectivity, and note-taking setup. Disclose purpose and any recording clearly, obtain proper consent, and remind participants they can stop anytime.

**Step 4 — Draft neutral tasks.** Describe the user's goal without naming button locations or the solution being tested.

**Step 5 — Align on observations.** Record task completion, missteps, hesitations, user questions, and post-task reflections.

### 6.2. Write Non-Leading Tasks

**Leading task:**

> "Click the 'Beginner' filter on the left and select a suitable Java course."

**Less-leading task:**

> "You are new to Java and want to find a fitting course to enroll in. Find a course you feel suits you."

The second task lets observers see whether learners discover filters on their own, understand level info, and decide confidently.

Facilitators should ask neutral prompts: "What are you looking for?", "What led you to pick that?", "What do you expect to happen next?" Avoid asking "That button is easy to see, right?" or jumping in to guide the moment a participant pauses.

### 6.3. Recording Task Results

| Observation | How to capture | Careful interpretation |
| --- | --- | --- |
| **Completion** | Completed unaided, completed with help, did not complete | Reflects task success under test conditions |
| **Path** | Steps taken and backtracking points | Shows where UI forces hunting |
| **Usage errors** | Misclicks, misread labels, mismatched course picks | Separate UI flaws from lack of domain knowledge |
| **Time** | Elapsed time from start to finish or stop | Long duration is not always bad if users carefully evaluate info |
| **Quotes** | Verbatim phrases tied to actions | Do not infer population percentages from one quote |
| **Post-task sentiment** | Perceived difficulty, confusion points, suggestions | Useful for explaining behavior; cross-check against actions |

A handful of sessions with a few participants often surfaces **prominent usability issues** within a specific user group. However, no magic participant count guarantees "finding every issue." Estimating error rates, comparing segments, or testing quantitative differences requires sample designs sized to the research question.

### 6.4. Wrapping Up the Session

After testing, ask about real-world goals and contexts, thank participants, and clarify any mocked parts if needed. When synthesizing notes, separate **what was observed**, **participant quotes**, **team interpretations**, and **proposed solutions**.

Example:

| Info type | Record |
| --- | --- |
| Observation | Participant returned to the list three times to check which course suits beginners |
| Quote | "I can't tell if this course expects prior Java." |
| Interpretation to verify | Prerequisite info lacks clarity in search results |
| Candidate fix to try | Display level tags and prerequisite summary directly on course cards |

If a user suggests "add a red button," understand **the problem they want solved** before treating a red button as mandatory. User-proposed solutions are helpful hypotheses, not automatically validated requirements.

## 7. Interviews, Surveys, and Support Channel Feedback

### Exploratory Interviews

Interviews should probe past behaviors and concrete goals. For example, rather than "Would you use a course recommender?", ask "Think of the last time you picked an online course—how did you search and compare options?" Ask them to walk through the situation, selection criteria, and difficulties faced.

Overly hypothetical questions like "If a perfect AI recommended courses, would you pay?" rarely yield reliable signals about real buying behavior.

### Surveys

Surveys offer broader reach for well-crafted questions, yet are sensitive to sampling, response rates, question framing, and non-response bias. Avoid double-barreled questions like "Were search and checkout easy?" because you cannot tell which part respondents rated.

When using rating scales, keep identical scales across compared groups and periods. Do not cite one average score as "users are satisfied" without checking response distributions and who answered.

### Customer Support Feedback

Support tickets, app reviews, and bug reports uncover severe cases analytics misses. Categorize them by **the user problem encountered** (e.g., "did not receive enrollment confirmation") rather than solely by internal team ("email bug").

Intense feedback from a few users deserves close attention, especially around payments, security, or accessibility; still, do not infer prevalence without cross-checking wider data.

## 8. Testing Changes: Prototypes, Betas, and A/B Tests

Not every hypothesis needs an A/B test. Match validation to risk, product maturity, user volume, and question type.

| Test method | Example | When appropriate |
| --- | --- | --- |
| **Paper / interactive prototype** | Compare two course-level tag layouts | Need to test comprehension before building |
| **Usability testing** | Watch learners pick courses on new UI | Need to locate friction and understand interaction causes |
| **Limited beta release** | Open new filters to opt-in users | Need to check stability, bugs, and live feedback |
| **Randomized A/B test** | Compare card info between groups A and B | Need to estimate causal impact on a defined metric |
| **Phased rollout** | Gradually raise share of users exposed | Need to watch operational risk and gather rollout feedback |

### 8.1. Designing a Disciplined A/B Test

Suppose a team tests whether adding level tags to course cards helps learners open fitting courses.

1. **Hypothesis:** Level tags help newcomers spot fitting courses, increasing course-selection completion rate.
2. **Variants:** A is current card; B adds clear level tags and prerequisites.
3. **Audience and randomization:** Randomly assign eligible subjects using a consistent unit—typically users—keeping variant assignment stable throughout the test.
4. **Primary metric:** Pre-define one outcome reflecting the goal, such as rate of newcomers successfully selecting an appropriate course under verified criteria.
5. **Guardrail metrics:** Watch errors, load time, user confusion, complaints, or adverse outcomes in related cohorts.
6. **Analysis plan:** Pre-specify start criteria, expected duration, needed sample size, handling of drop-offs, and early-stop rules for harm.
7. **Conclusion:** Verify assignment balance, data quality, effect magnitude, and uncertainty before rolling out broadly.

**Randomization** reduces bias between groups, yet cannot rescue broken tracking, unstable assignment, cross-contamination, or non-representative samples. Peeking repeatedly mid-test and calling a winner as soon as metrics spike invites false conclusions unless proper sequential rules are used.

### 8.2. Example of Interpreting Results

A hypothetical experiment reports task completion of **40%** in group A and **44%** in group B:

- **Absolute difference:** 44% − 40% = **4 percentage points**.
- **Relative change vs. A:** (44% − 40%) / 40% = **10%**.

These differ; never describe a 4-**percentage-point** rise as "4%." More importantly, two bare percentages **cannot establish that B reliably beats A**. Inspect participant counts, assignment checks, uncertainty intervals, key segment behavior, guardrails, and data integrity.

If existing behavior causes clear harm or breaks safety, security, or accessibility standards, fix it as a quality obligation; never delay critical fixes just to measure effect sizes via A/B tests.

## 9. From Feedback to Product Backlog Decisions

Feedback creates value when it drives **better decisions**. Not every comment becomes a user story. Triage findings before prioritizing.

### 9.1. Triaging Findings

| Finding type | Example | Potential action |
| --- | --- | --- |
| Severe functional or quality defect | Enrollment succeeds without granting course access | Prioritize fix, scope impact, add regression tests |
| Observed usability obstacle | Newcomers cannot distinguish beginner vs. advanced courses | Test copy, navigation, or presentation edits |
| Evidenced new need | Learners often want to bookmark courses for later | Consider new user story / increment by value |
| Solution request with unclear need | "Need a chatbot on every page" | Investigate task and problem before building |
| Conflicting or insufficient data | One segment rates high while another rarely uses it | Split segments, audit tracking, research further |

### 9.2. Writing Problem-Based User Stories

**Finding:** In tests, newcomers repeatedly return to results to hunt for course prerequisites.

**Proposed user story:**

> As a Java beginner, I want to see course level and prerequisites directly in search results, so that I can pick a fitting course without opening multiple pages to guess.

**Sample acceptance criteria:**

- Result cards show level and prerequisites whenever the course provides them.
- When metadata is undefined, the UI never guesses a level; handle consistently.
- Content is legible and operable across target screen sizes and chosen assistive technologies.
- Card details stay consistent with course detail pages; updates keep search accurate.

**Value hypothesis:** Newcomers identify fitting courses faster and enroll in wrong courses less often. After delivering the increment, track task success and relevant feedback.

Avoid acceptance criteria like "100% user satisfaction" or guaranteeing metric lifts. Acceptance criteria state **required system behavior and quality**, while outcome hypotheses are verified post-release.

### 9.3. Prioritizing with Context and Evidence Strength

When ordering the backlog, the Product Owner and stakeholders weigh **expected value, user impact, risk, cost, urgency, testability, and evidence uncertainty**.

For instance, a bug blocking paying learners from accessing courses outranks a button-color request even if the color change received more votes. A low-cost, cleanly testable tweak may precede a massive initiative with unproven demand.

Feedback does not replace product accountability. In Scrum, the Product Owner is accountable for effective Product Backlog management; developers and stakeholders supply needed evidence and expertise.

## 10. End-to-End Example: Improving Course Search and Enrollment

Suppose a team builds an online learning platform for career-switchers entering software engineering.

### Initial Situation

After shipping course search, analytics shows many users view search results without opening course details. Support receives questions: "Which course is for zero-coding beginners?" and "Does Java Basics require algorithms first?"

The team does not yet know whether the root cause is **poor search relevance**, **confusing course info**, or **casual market browsing**.

### Step-by-Step Learning Plan

| Step | Activity | Potential decision |
| --- | --- | --- |
| 1. Validate signal | Audit event definitions and funnel; split new vs. returning learners | Which group actually experiences the drop-off? |
| 2. Discover | Interview newcomers on their latest course selection | What criteria drive their choice? |
| 3. Observe | Watch learners pick a course on current UI | How do they interpret labels and filters? |
| 4. Test before heavy build | Add level/prerequisite tags to a prototype | Does it noticeably cut confusion in test tasks? |
| 5. Deliver small increment | Add validated info to course cards, integrate, and test | Can users operate the addition safely? |
| 6. Monitor post-release | Track funnel, support inquiries, and device segments | Did outcomes improve; any adverse effects? |

### A Hypothetical Research Result

Six newcomers join exploratory prototype tests. Four previously could not tell "Java Foundation" apart from "Java Core"; after seeing level tags and prerequisites, they explained their choices accurately.

This shows **a usability issue worth fixing and a promising option in the test group**—not proof that "67% of all users struggle" or "new cards guarantee higher revenue." The team uses it to greenlight a bounded rollout and keep observing live behavior.

### When Evidence Cuts Both Ways

Suppose post-release users interact more with level tags yet enrollment rate stays flat. Neither dismiss the change as useless nor declare victory blindly:

- Tags may help **prevent wrong-course enrollments**, keeping signups flat while improving later course completion.
- Learners may realize a course is unsuited and skip enrolling—potentially a good outcome for them.
- Catalog quality or pricing could be the dominant barrier.
- Tracking might misattribute who actually saw the tags.

Return to **user goals** and identify meaningful long-term outcomes. Avoid optimizing clicks in ways that lure learners into unsuitable courses just for short-term conversion numbers.

## 11. Bringing Feedback into Scrum, Kanban, and XP

### Scrum

Scrum establishes an inspection and adaptation rhythm through Sprints. A DoD-compliant Increment anchors useful feedback, and Sprint Review lets the Scrum Team and stakeholders inspect results, discuss context changes, and adapt the Product Backlog.

Teams can run usability checks pre-implementation, use prototypes during story refinement, and gather live signals once Increments reach users. **Sprint Review is not the only time feedback is allowed**, and finishing a Sprint does not mandate immediate public launch.

### Kanban

With Kanban, teams capture continuous feedback and visualize stages like "needs research," "validating," "implementing," or "evaluating outcomes" depending on workflow design. Limiting WIP, tracking lead times, and tuning pull policies keep valuable learnings from rotting in long queues.

Avoid opening too many parallel research threads. Prioritize key questions and finish learning loops before starting more unstaffed investigations.

### Extreme Programming (XP)

XP emphasizes rapid feedback, evolutionary design, automated testing, continuous integration, and small releases. These practices let teams ship quality increments quickly to test hypotheses. Accessible customer representatives and clear acceptance test examples tie user findings directly to required software behavior.

**Shared thread:** Product feedback tells us *what* to build or adjust; process feedback helps the team improve *how* it gathers, interprets, and acts on that knowledge.

## 12. Privacy, Accessibility, and Participant Care

Good data collection is **justified, transparent, and restrained**. Learning about a product never justifies harvesting every possible behavior or personal detail.

- **Clear purpose:** log only data needed for stated product and operational questions.
- **Notice and valid legal basis:** comply with laws, organizational policies, and consent/opt-out controls where required; never assume accessible data is fair game for analytics.
- **Minimize sensitive data:** avoid pushing private study content, payments, or direct identifiers into analytics tools unnecessarily; limit access and retention.
- **Respect test participants:** state goals, what is recorded, and right to stop; never pressure participants or make them feel personally tested.
- **Inclusion and accessibility:** include people using diverse devices, accessibility tools, newcomers, and veterans when appropriate. Do not test solely with UI-savvy staff.
- **No deceptive patterns:** never boost conversion by tricking users, hiding fees, or making cancellation hard.
- **Prioritize fixing harms:** upon finding security flaws, data loss, severe accessibility blocks, or clear harm, fix urgently rather than delaying just to gather A/B statistics.

Hashing IDs or aggregating metrics lowers risk without automatically guaranteeing full anonymization. Querying combined attributes can re-identify individuals; govern access and reporting carefully.

## 13. Common Mistakes When Gathering Feedback

**1. Only asking users what features they want.** Users describe solutions using tools they know, while root problems differ. Ask about goals, context, actual past usage, and observe tasks.

**2. Treating analytics as root cause.** High checkout abandonment shows *where* to look, not whether button color or business rules caused it.

**3. Extrapolating population rates from a few interviews.** Qualitative sessions uncover problems and hypotheses; estimating rates needs statistical sampling.

**4. Studying only active current users.** People unable to sign up, who churned, or never succeeded may face obstacles active-user data misses.

**5. Leading test tasks.** Pointing participants to button locations hides discoverability and comprehension issues; assign realistic goals.

**6. Running A/B tests without hypotheses or stopping rules.** Scanning many metrics to pick whichever rose invites false conclusions. Pre-specify question, primary metric, guardrails, and analysis plan.

**7. Tracking clicks alone.** Engagement can climb while errors, task time, or learning completion worsen. Pair outcome and quality metrics.

**8. Collecting data that drives no decisions.** Dashboards and interview notes matter only when tied to concrete actions, owners, and review dates.

**9. Treating all feedback requests as equal priority.** Weigh severity, reach, product goals, cost, risk, and evidence strength.

**10. Changing too many variables at once.** Altering search ranking, pricing, level tags, and signup flows together makes isolating impact nearly impossible. When unavoidable, note inference limits.

## 14. Case Exercise: Post-Release Feedback on Enrollment

A team building an online learning platform just launched course enrollment. In week one, they observe:

- 1,200 unique visitors view course detail pages.
- 480 start enrollment.
- 300 complete enrollment.
- Support gets frequent questions: "Did my enrollment go through?"
- Several mobile users say they saw no confirmation message after tapping the button.

These are **hypothetical exercise figures**. Assume events fired accurately and each later step is a subset of the prior step's users.

### Questions

1. Calculate **enrollment-start rate per detail view**, **completion rate per start**, and **completion rate per detail view**.
2. State at least three hypotheses explaining why many start yet fail to finish.
3. Choose one qualitative method and write a non-leading test task.
4. Propose one small testable change, with acceptance criteria and post-delivery signals to monitor.
5. Why should you not immediately conclude "just make the Enroll button bigger"?

### Suggested Reference Answers

**Q1:** Start rate per detail view is **480 / 1,200 = 40%**; completion rate per start is **300 / 480 = 62.5%**; completion rate per detail view is **300 / 1,200 = 25%**.

**Q2:** Plausible hypotheses include submission errors, mobile confirmation messages being obscured or hard to notice, unclear enrollment requirements, slow server processing, or users changing their minds. Three numbers alone cannot pinpoint the cause.

**Q3:** Run usability testing with target mobile users. Assign task: "You want to enroll in this course to start studying tonight. Proceed until you are confident your enrollment is complete." Watch whether users notice confirmation status, tap repeatedly, or exit mid-flow.

**Q4:** If observation confirms unclear confirmation visibility, test a clear confirmation screen and loading/disabled button state during submission. Acceptance criteria: success shows only once enrollment truly succeeds, errors show clearly, repeated taps create no duplicate enrollments, and UI works on target mobile devices. Monitor completion rate, submission errors, repeat-click rate, and post-release support tickets.

**Q5:** Current data does not show whether the button is hard to see; many users already tapped start yet dropped afterward, pointing to processing or confirmation steps. Verify the cause before committing to a specific solution.

### Extension Exercise

Build a small table comparing **mobile users** and **desktop users**: starters, completers, completion rate, and enrollment errors. If the two groups diverge sharply, what would you inspect about tracking, workflow, network speed, and user traits before concluding a cause?

## 15. Pre-Collection and Usage Checklist

Before launching a study or instrumentation, ask:

1. **Goal:** Which product decision needs evidence? What user value is at stake?
2. **Audience:** Who are target users? Are key segments missing from data?
3. **Method:** Do we need behavior observation, contextual inquiry, usability testing, or controlled impact checks?
4. **Measurement:** Are events, samples, timeframes, metric formulas, and data-quality checks defined?
5. **Trust and ethics:** Is data accurate and lawfully gathered? Are participants treated respectfully?
6. **Interpretation:** What is observed fact, what is hypothesis, and what are inference limits?
7. **Decision:** What will the team build, fix, defer, stop, or investigate next? Who owns priority and sign-off?
8. **Continued learning:** After shipping the increment, when will impact and side effects be reviewed?

**Takeaway:** Agile encourages delivering valuable software early to learn from reality. **Usage data shows behavior; user tests and interviews explain context; controlled experiments test impact; the product backlog turns learning into decisions.** Value lies not in hoarding feedback, but in using sufficiently trustworthy evidence to help users reach their goals better with each cycle.
