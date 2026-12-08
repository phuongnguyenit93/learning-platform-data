# Distinguishing Knowns, Assumptions, and Unknowns to Explore

In software development, teams often have to make decisions before having complete information: do users really need this feature, can the technical solution handle the load, or is testing wait time the cause of slow releases? If every claim is presented as fact, the team easily builds the wrong product or plans based on untested beliefs.

This lesson belongs to the **Empirical Mindset** chapter of the **AGILE_DEVELOPMENT** module. Agile thinking aims at delivering value incrementally, gathering early feedback, and continuously improving. To do that, the team needs to clearly distinguish between **what is known based on evidence**, **assumptions currently used to make decisions**, and **unknowns that need exploration**. This distinction helps turn uncertainty into testable questions by working in small batches, observing results, and updating decisions.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Classify a statement as a known, an assumption, or an unknown to explore, while identifying missing evidence.
- Distinguish **observation**, **interpretation**, **hypothesis**, and **decision**; avoid turning a single piece of feedback into a firm conclusion.
- Specify the confidence level, applicable scope, and timestamp of what the team considers known.
- Turn a critical assumption into a testable question, choose an appropriate discovery method, and set evaluation criteria before execution.
- Incorporate what was learned into the backlog, user stories, Sprint plan, or workflow without equating “done building” with “value delivered”.

## 2. Three Categories of Knowledge to Separate

Suppose a team builds an online learning platform and receives a request: “Add a study reminder feature so learners return more often.” Consider three ways of stating this:

1. “In the past 30 days, 28% of new learners returned to open a lesson within seven days after their first lesson.” This **can be a known fact**, if the figures are verified and the target group and time window are clearly defined.
2. “Learners do not return because they forget about the course.” This is an **assumption about the cause**, not confirmed solely by a low return rate.
3. “What is the main reason learners drop off, and do reminders change their behavior?” This is an **unknown to explore**.

| Category | Nature | Check Questions | How to Handle |
| --- | --- | --- | --- |
| **Known (evidence-backed)** | Information or a conclusion with sufficiently reliable grounds **within the stated scope** | Where did the evidence come from? When was it measured? Who does it apply to? Can it be re-verified? | Record source, definition, limitations, and timestamp; use as input for decisions |
| **Assumption** | Something the team temporarily treats as true, even without strong enough evidence to rely on with certainty | What are we believing? If wrong, what are the consequences? Can it be disproven? | State explicitly, assess risk, formulate a hypothesis to test when needed |
| **Unknown / Question** | Knowledge gap, conflicting data, or an unanswered question lacking an adequate answer | What exactly do we need to know in order to make which decision? | Choose an appropriate learning method, owner, timing, and stopping criteria for discovery |

**Known does not mean eternal truth.** A measurement accurate last month may not represent next month; a statement true for mobile learners may not hold for desktop learners. “Known” should always be accompanied by **source, time, scope, and confidence level**.

**An assumption does not mean a mistake.** Every design and plan requires temporary assumptions. Problems arise when the team forgets they are assumptions, especially when the cost of being wrong is high.

**An unknown to explore is not just a vague question.** A question like “Is the product good?” rarely leads to action. A question like “For new learners who completed their first lesson, what prevents them from continuing within seven days?” narrows down the user, behavior, and time window.

### These Three Categories Can Change Over Time

~~~mermaid
flowchart TD
    A["Initial statement"] --> B{"Sufficient reliable evidence<br/>for the decision scope?"}
    B -->|Yes| C["Known<br/>record source and limitations"]
    B -->|Not yet| D{"Implicitly treated<br/>as true?"}
    D -->|Yes| E["Assumption<br/>state risk if wrong"]
    D -->|No| F["Unknown to explore<br/>turn into a question"]
    E --> G["Design verification method"]
    F --> G
    G --> H["Collect observations and data"]
    H --> I["Evaluate evidence, limitations,<br/>and decision impact"]
    I --> C
    I --> E
    I --> F
    C --> J["Context changes or<br/>new conflicting evidence"]
    J --> F
~~~

The diagram is a practical way of thinking, not a rigid process. A hypothesis may be disproven, partially supported, or remain inconclusive after testing. In such cases, the team must preserve the true level of certainty rather than forcing results into an absolute “true/false.”

## 3. Distinguishing Observation, Interpretation, Hypothesis, and Decision

A common thinking trap is jumping straight from an observation to a conclusion about the cause. The following four layers help break that leap:

| Layer | Example in an Online Learning Product | Note |
| --- | --- | --- |
| **Observation / raw fact** | “In the research session, 6 out of 8 participants did not see the ‘Continue Learning’ button in the first 20 seconds.” | This is what was **observed in eight participants**; it does not yet represent all learners |
| **Interpretation** | “The button placement may be hard to notice.” | A plausible explanation, not yet a confirmed conclusion |
| **Testable hypothesis** | “Moving the ‘Continue Learning’ button to a more prominent area will help new learners find the right lesson faster.” | Specifies target users, change, and expected impact to test |
| **Decision** | “Test two layouts with a group of users and measure task completion rate before broad rollout.” | Action based on current knowledge, with a mechanism to keep learning |

The statement “Six out of eight people did not see the button” and “75% of learners do not see the button” are **not equivalent**. The first accurately describes a small observed sample; the second generalizes to a population without a sufficiently representative sample.

Similarly:

- **Fact:** A customer says “I need to export a PDF report.” **Unverified interpretation:** “All customers need a PDF export feature.”
- **Fact:** A bug appears after deployment. **Assumption:** “The new deployment definitely caused the bug.” Need to investigate timing correlation, the changeset, logs, and reproduction conditions.
- **Fact:** The previous Sprint completed fewer backlog items. **Assumption:** “The team performed poorly.” Multiple causes may exist: items were too large, external dependencies, unclear Definition of Done, or declining technical quality.

A helpful habit in meetings is to ask: **“What is the evidence, what is our interpretation, and what would change our minds?”**

## 4. Knowns Need Source, Scope, and Expiration

When recording knowns, avoid bare claims like “The system handles 5,000 users” or “Customers like the new interface.” A reliable statement should at minimum indicate:

1. **Content:** specifically what was observed or verified.
2. **Source:** system events, analytics reports, user research, load tests, or verified technical documentation.
3. **Scope:** user type, device, environment, version, region, and applicable conditions.
4. **Timestamp:** when the evidence was produced and whether it is still relevant.
5. **Limitations:** missing data, margin of error, sampling bias, or unmeasured effects.

Good example:

> “In the load test on 10/11, the staging environment with configuration X handled 500 concurrent requests for 15 minutes, with p95 response time of 420 ms and an error rate of 0.2%. These results do not prove that production can handle the same load.”

The statement above is far more valuable than “The system is fast enough” because the team knows what was measured and what has **not** been proven. The numbers are solely illustrative values for a learning scenario.

### Confidence Level Is Another Dimension

An internal rating scale can be added:

| Level | Example | How to Use |
| --- | --- | --- |
| **High within clear scope** | Repeatable automated test results, with source code/version and execution conditions | Use for decisions within the tested scope; continue monitoring when the system changes |
| **Medium** | Behavioral data over an adequate period, though user segmentation is incomplete | Use provisionally for prioritization; avoid conclusions beyond scope |
| **Low** | A single interview, personal opinion, or data without consistent definitions | Log as a signal, generate questions, and verify further before major decisions |

This scale is simply a **communication convention**. There is no magic formula turning “high confidence” into “100% true.” At the same time, not every decision requires the same certainty: renaming a button label requires less evidence than replacing an entire database.

## 5. Identifying Types of Assumptions in Product and Process

A backlog often contains more **hidden assumptions** than written questions. Use the table below to review before making large investments:

| Assumption Category | Common Statement | Risk if Wrong | What to Verify |
| --- | --- | --- | --- |
| **Desirability / Value** | “Learners want email reminders.” | Building a feature few need or that annoys users | Is there a real problem, who has it, how often, and with what impact? |
| **Usability** | “Users will understand this icon.” | Feature works as built but is hard to use | Can users find, understand, and complete the task? |
| **Technical Feasibility** | “The current service saves progress reliably on unstable networks.” | Data loss bugs, rework costs | Test edge cases, synchronization, and recovery |
| **Business / Operational Viability** | “This approach won’t increase support costs.” | Higher costs, reduced sustainability | Notification sending costs, operations, support, and measurable benefits |
| **Quality and Safety** | “There is no sensitive personal data in this tracking event.” | Collecting or processing data beyond intended purpose | Audit data fields, access permissions, retention, and applicable requirements |
| **Coordination and Planning** | “The partner team will deliver the API next week.” | Sprint Goal or release depends on things outside team control | Is there a commitment and a testable integration stub? |
| **Measurement** | “The ‘lesson_completed’ event always reflects that the learner actually finished the lesson.” | Decisions based on flawed metrics | Review event firing points, duplicate firing cases, and calculation rules |

There are **foundational** assumptions: if wrong, the entire solution direction must change. There are **detail** assumptions: if wrong, the team only needs minor adjustments. The team should surface foundational assumptions first, especially those combining **high uncertainty and high impact**.

### Turning a Vague Assumption into a Testable Hypothesis

Vague assumption: “Learners like reminders.”

More concrete hypothesis:

> “For new learners who completed the first lesson but have not returned after three days, sending **one reminder linking directly back to the lesson** will increase the seven-day return rate compared to a group receiving no reminder, without causing the notification opt-out rate to exceed an acceptable threshold.”

To use this in an experiment, the team must further specify: which users are included, which event measures “returning to learn,” the time window, feasible sample size, what lift is worthwhile to roll out, side-effect thresholds, and how differences will be evaluated. Not every discussion needs to become a statistical study, but major decisions need clear criteria defined upfront.

A good hypothesis **can be wrong**. A statement like “Some people will definitely like it” is nearly impossible to disprove and offers little help in decision-making.

## 6. From Unknowns to Useful Discovery Questions

“We don’t know” is not enough to start investigating. Questions should tie directly to an **upcoming decision**.

| Too Broad | Better Discovery Question | Decision Supported |
| --- | --- | --- |
| “What do users think of the app?” | “At which step do learners drop off when trying to resume an in-progress course?” | Should we prioritize fixing the resume-learning flow? |
| “Should we adopt a new technology?” | “Does the current solution meet load and resilience targets in scenario X?” | Continue with the current architecture or test an alternative? |
| “When will it be done?” | “For similar work items, how is completion time from start to Done distributed?” | Set time expectations and adjust WIP |
| “Do customers want this feature?” | “Which user group faces this problem, how do they currently solve it, and are they willing to change behavior?” | Invest in building or stop? |
| “Why are Sprints slow?” | “In the last 4 Sprints, how much time did work spend waiting for review, external dependencies, and bug fixes?” | Which bottleneck should we test a process change on? |

**Identified unknowns** are often called *known unknowns*: “We know we don’t yet know the error rate under weak network conditions.” *Unknown unknowns* are issues the team has not yet thought of. Teams cannot list all unknowns upfront, but can create conditions for them to surface: deliver small slices, test with real users, invite diverse perspectives, test edge cases, and review assumptions after every cycle.

Not every question needs immediate research. Prioritize a question early if it could change a major decision, introduce significant risk, or create long-lasting dependencies. Low-impact questions can be logged to verify when the time is right.

## 7. Prioritizing Discovery: Uncertainty, Impact, and Cost of Learning

Teams have finite time. If they only verify what is easy to measure, they may gather lots of numbers while leaving critical risks unresolved.

A simple evaluation approach:

- **Uncertainty:** how little evidence do we currently have?
- **Impact if wrong:** could the decision cause rework, customer churn, release delays, or severe bugs?
- **When we need to know:** is an answer needed before an upcoming commitment or decision?
- **Cost and speed of discovery:** is there a faster, cheaper, and safer way to learn than building the full feature?

| Assumption | Uncertainty | Consequence if Wrong | How to Handle |
| --- | --- | --- | --- |
| “Users are willing to enable notifications for all courses.” | High | High: easily annoys users and erodes trust | Scenario-based interviews, test opt-in choices and measure acceptance rate |
| “The current API supports idempotent progress updates on retries.” | Medium | High: potential data corruption | Create technical spike and test duplicate submission cases |
| “Changing the button color from gray to green makes it easier to notice.” | Medium | Low if easily reversible | Test in a prototype or small group after higher-priority assumptions |
| “A stakeholder unit will respond today.” | High | Medium to high if blocking the Sprint Goal | Request confirmation and prepare dependency mitigation options |

There is no need to assign pseudo-precise scores to every cell. The table’s purpose is to get the team to **articulate risks explicitly**. When consequences involve security, safety, data integrity, or compliance obligations, appropriate controls are needed even without extensive historical data.

### Choosing the Right Learning Method for the Question Type

| What You Want to Learn | Useful Methods | Evidence Obtained | Limitations to Note |
| --- | --- | --- | --- |
| What difficulties users face and why | Past-experience interviews, contextual observation | Context, motivation, obstacles, current workarounds | Self-reports and small samples do not directly measure population frequency |
| Can users find a button or complete a task | Usability testing with a prototype | Directly observed friction, task time, and completion rate in test sample | Requires suitable participants; results depend on the scenario |
| How many people perform a behavior | Event and funnel analysis with clear definitions | Frequency, segments, drop-off points in the flow | Correlation does not prove causation |
| Does the technology meet requirements | Spike, proof of concept, load test, integration test | Constraints, limits, or feasibility evidence in a test environment | A prototype does not prove production readiness |
| Does a change cause an improvement | Controlled experiment / randomized grouping if appropriate | Stronger causal evidence than before–after observation | Must control bias, sample size, duration, and side effects |
| Why work is delivered slowly | Workflow observation, cycle time/WIP data, team discussion | Wait points, variation, dependencies, and impediments | Measurement milestones must be defined consistently |

**The cheapest test is not always the best.** A poll asking “Would you like this feature?” may be cheap but is too weak to justify a major investment. Choose **the smallest test that produces good-enough evidence for the decision**.

## 8. The Empirical Mindset Cycle in Agile

~~~mermaid
flowchart LR
    A["1. State the decision<br/>to be made"] --> B["2. Separate knowns,<br/>assumptions, questions"]
    B --> C["3. Pick the risk<br/>to learn first"]
    C --> D["4. Design the test<br/>and evaluation criteria"]
    D --> E["5. Execute, observe,<br/>gather evidence"]
    E --> F["6. Update knowledge<br/>and decision"]
    F -->|"New questions emerge"| B
    F -->|"Sufficient evidence"| G["Deliver next value slice<br/>and continue monitoring"]
~~~

### Step 1 — State the Decision Clearly

Example: “Should we spend two Sprints building an email reminder system or prioritize improving the resume-learning button?” When the decision is clear, the team knows **what kind of evidence** to gather. Without a clear decision to make, discovery easily stretches into endless information gathering.

### Step 2 — List What Is Known and Unknown

Write down verified facts (“7-day return rate is X in segment Y”), assumptions (“Forgetting is the main reason”), and questions (“What non-intrusive approach helps learners return?”) separately. Cite sources and gaps instead of arguing by job title or seniority.

### Step 3 — Pick the Risk to Learn First

If users do not have a problem worth solving, the technical feasibility of an email service is no longer the first risk. If demand is proven but data-loss risk is high, technical correctness must be proven before release. Ordering depends on **the decision and consequences if the assumption is wrong**.

### Step 4 — Design Verification Before Looking at Results

Specify: target users, change or observation method, metrics, duration, data source, decision-supporting threshold, guardrail metrics, and fallback plan if results are unclear. Pre-defining these reduces the habit of cherry-picking favorable numbers after the test.

### Step 5 — Observe Unexpected Results Too

Execute small and controlled: interview a few suitable users, build a prototype, run technical checks, or roll out to a limited group if safe. Pay attention to disconfirming evidence, missing data, and measurement bugs. If an experiment fails, the lesson is still valuable when it prevents an expensive wrong decision.

### Step 6 — Decide and Record What Was Learned

Valid choices include: **proceed**, **pivot solution direction**, **test further due to insufficient evidence**, or **stop investing**. Not every test yields an immediate conclusion. After deciding, update the backlog, acceptance criteria, risks, and workflow.

## 9. End-to-End Example: Why Do Learners Not Return?

A training platform team wants to improve how learners continue a course after their first lesson. The figures below are **illustrative assumptions** for practicing classification; they are not real research findings.

### 9.1. Initial Knowledge State

| Statement | Initial Classification | Why |
| --- | --- | --- |
| “Over 30 days, 2,000 new learners started the first lesson; 600 completed it; of those 600, 180 opened the next lesson within seven days.” | **Conditionally known** | Only after confirming unique user counting, definitions of “completed” and “opened next lesson,” log source, and data completeness |
| “Most learners drop off because they forget to return.” | **Assumption** | Logs show behavior, not directly the underlying cause |
| “Sending a reminder email after three days will solve the problem.” | **Solution assumption** | Unknown whether users want emails or whether emails drive positive change |
| “Among the 600 who completed it, what prevented the remaining 420 from opening the next lesson within seven days?” | **Unknown to explore** | Open question about context and causes |
| “How many people genuinely did not see the ‘Continue Learning’ button?” | **Unknown to explore** | Requires usability testing or appropriate behavioral analysis |

If 180/600 people opened the next lesson within seven days, the rate is **30% of the 600-person cohort**. Do not say “30% of all learners return,” because the denominator and conditions have changed. This is a classic example of how an accurate number turns into a false conclusion when stripped of context.

### 9.2. Research Questions and Initial Evidence

The team selects two questions:

1. Do learners want to continue but cannot find the right place, or do they not have an immediate need to return?
2. If intervention is needed, does improving the resume-learning flow or sending email reminders bring greater benefit with less annoyance?

The team checks event data integrity, observes learners trying to find their in-progress lesson, interviews them about a recent drop-off, and analyzes device segments. In a hypothetical usability test session, some learners had to open multiple screens to find the lesson; many others said they intentionally paused due to personal schedules. Both findings indicate **multiple plausible causes**, so mass reminders may not be the right solution.

The team does not extrapolate counts from a small study into a percentage for all learners. Qualitative findings help form and select hypotheses; behavioral metrics help estimate prevalence when properly collected.

### 9.3. Choosing an Incremental Experiment

Prioritized hypothesis:

> “For new learners who completed the first lesson, placing the ‘Continue Learning’ button on the course page and opening the exact next uncompleted lesson will increase the seven-day next-lesson open rate without increasing navigation errors or support requests.”

The team builds a small slice: saving progress, displaying the next lesson title, testing multi-device scenarios, and doing a controlled rollout. If user volume and conditions permit, the team can compare the old and new experiences using randomized assignment. If sample size is small, the team can prioritize usability observation, qualitative data, and a pilot, while **not claiming proven statistical impact**.

| Experiment Component | Design Example |
| --- | --- |
| **Target audience** | New learners who just completed the first lesson, consistently identified by account |
| **Variable changed** | Position and behavior of the “Continue Learning” button; keep other factors stable if possible |
| **Primary metric** | Rate of opening the next lesson within seven days of completing the first lesson |
| **Secondary metrics** | Time to find the lesson, navigation error count, next-lesson completion rate |
| **Guardrail metrics** | Progress-loss errors, support ticket count, performance impact |
| **Decision criteria** | Pre-defined practically meaningful improvement, sufficiently reliable evidence, rollout scope, and side-effect thresholds |
| **If results are unclear** | Check sample size, segments, observation window, measurement quality; decide whether to test further or avoid heavy investment |

For example, if the observed rate rises from 30% to 33%, the team **must not automatically conclude** the new UI caused a 3 percentage-point increase: they must inspect group assignment, sample size, random variation, timing, and concurrent changes. **Observed difference** and **verified causal effect** are two different things.

### 9.4. Updating Knowledge After One Learning Cycle

Suppose usability research shows many test participants find the new button faster, yet post-pilot behavioral data is insufficient to conclude long-term retention increased. The knowledge table should be updated honestly:

| Before Testing | After Testing | Action |
| --- | --- | --- |
| Assumption: current button is hard to find | **Qualitative evidence in test sample** that old placement caused difficulty | Keep new design to verify further with target users |
| Assumption: new button increases return rate | **Insufficient evidence** on long-term lift | Track defined metric over an appropriate period |
| Assumption: email is the best approach | Still an **untested assumption** | Do not build at scale yet; research acceptance and side effects if needed |
| Known in 30-day sample: 180/600 learners opened next lesson | Remains the **pre-change baseline within measured scope**, provided data quality holds | Use for subsequent comparison; do not misstate denominator |

The team learned something useful even without declaring “the feature succeeded.” This is the spirit of **empiricism**: decide based on current evidence, stay transparent about limitations, and adapt to new information.

## 10. Connecting Empirical Thinking to Agile Practices

### Product Backlog and User Stories

A **Backlog** is not just a list of “features to build”; it can reflect opportunities, user problems, risks, and learning tasks. A user story describes a desired need, yet the story itself does not prove that need exists widely. For example:

> “As an in-progress learner, I want to resume the exact lesson where I stopped so I don’t have to search for it manually.”

Teams can attach fields to a user story: evidence of the problem, solution assumptions, acceptance criteria, and post-release evaluation method. **Acceptance criteria** define how the software should behave; **value validation criteria** show whether the solution actually helps. They are related but do not replace each other.

### Scrum: Transparency, Inspection, and Adaptation

Scrum is founded on empiricism, with three pillars: **transparency, inspection, adaptation**:

- **Transparency:** stakeholders understand work status, quality, risks, and uncertainties. The Definition of Done clarifies when an Increment meets quality standards.
- **Inspection:** the team examines the Increment, progress toward the Sprint Goal, product feedback, and collaboration; using real information rather than cosmetic reporting.
- **Adaptation:** updating plans and ways of working based on what was just learned. The Product Backlog may be adjusted after Sprint Review; the Sprint Retrospective focuses on improving how the team works.

The **Sprint Goal** preserves direction while the team learns and adjusts work details. Do not use “Agile means flexible” as an excuse to constantly change goals arbitrarily or lower quality to hit a date. The Increment must still meet the Definition of Done.

A Spike or discovery experiment can reduce uncertainty, but organizing it in Scrum must tie to value and appropriate goals; do not turn an entire Sprint into research with no clear output.

### Kanban and Lean: Measuring Flow, Verifying Bottlenecks

In workflow management, claims like “Review is always slow” need data on wait time, work item age, cycle time, WIP, throughput, and real observation. For instance, if work often waits days for testing, the team can try limiting WIP or swarming on blocked items, then check whether completion time improves without increasing defects.

Lean reminds teams to view the **entire value stream**; optimizing coding time may have little effect if the bottleneck lies in approvals, releases, or misunderstood requirements. Little’s Law and flow metrics are helpful when measurement boundaries are clear and data is adequate; formulas should not be used to make rigid promises for an individual item.

### XP and Technical Practices: Hypotheses Exist in Code Too

The assumption “every progress save succeeds” can be tested with automated tests under intermittent network conditions; “refactoring does not alter behavior” needs a regression suite; “every change integrates cleanly” needs continuous integration and fast feedback. TDD, refactoring, CI, integration testing, and small releases turn **technical risk** into early signals, supporting product adaptability.

## 11. Practical Tool: Knowledge and Assumption Register

No complex tool is needed to start. A shared table, updated during work, can trace from assumptions to evidence and decisions:

| ID | Statement / Question | Status | Evidence or Gap | Impact | Next Verification | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| K-01 | 180/600 learners who completed lesson 1 opened the next lesson within 7 days in period A | Conditionally known | Event report; need to verify definitions and scope | High | Audit log source and segments | Product + Analytics |
| A-02 | Learners do not return mainly because they forget | Assumption | No direct evidence on cause | High | Interview about recent drop-off experience | Product Owner |
| U-03 | Is the “Continue Learning” button easy to find on mobile? | To explore | No mobile usability test yet | Medium–High | Task observation with target learners | Design + Engineering |
| A-04 | Saving progress offline does not lose data | Technical assumption | No offline/retry test yet | High | Write tests and simulate network failures | Developers |

A quality record should be updated as evidence emerges, noting **recorded date**, **source**, **context**, **related decision**, and **what would make the team reconsider**. There is no need to maintain this table as bureaucracy; it simply helps the next person understand the logic behind decisions.

### Short Template for a Risky Assumption

~~~text
Decision to make:
  Should we prioritize feature X in the upcoming development cycle?

Knowns:
  [Facts + source + time + audience + limitations]

Critical assumption:
  [If this is wrong, how will the decision be affected?]

Unknown to explore:
  [Specific question needed to make the decision]

Hypothesis:
  [Target audience] + [change] + [expected impact]

Verification method:
  [Method] + [metrics/observations] + [timeframe] + [sufficient evidence threshold]

Result:
  [Supporting/disconfirming/inconclusive evidence + limitations]

Next decision:
  [Proceed, adjust, test more, or stop] + [owner]
~~~

## 12. Common Pitfalls

**1. Turning a senior person’s opinion into fact.** Experience helps formulate good hypotheses, but “I believe” must be separated from “what we measured/observed and under what conditions.”

**2. Calling data “evidence” without checking how it was collected.** A pretty chart may still rely on duplicate events, a wrong denominator, or missed users. Mathematical precision cannot rescue a flawed definition.

**3. Confusing correlation with causation.** Users who enable notifications may return more often simply because they are already more engaged. Observing two traits together does not prove notifications caused the effect.

**4. Only looking for signals that confirm your view.** If the team already favors an email solution, they easily overlook users who dislike emails. Actively ask “What evidence could disprove this hypothesis?”

**5. Avoiding recording assumptions out of fear of looking uncertain.** Making uncertainty visible is a prerequisite for transparency; faking certainty reduces the chance of getting early feedback.

**6. Trying to measure everything before starting.** Not every decision needs lengthy research. For small, easily reversible, low-risk changes, teams can test safely and monitor. For security, data loss, or high-impact risks, verification rigor must be higher.

**7. Equating feature completion with a validated value hypothesis.** Software working as specified is evidence of **implementation**; whether users benefit requires evidence from real usage and product goals.

**8. Running tests without pre-defined evaluation criteria.** Once numbers arrive, teams easily pick a favorable metric or shift the time window to declare success.

**9. Using a small group’s results to generalize to all users.** Qualitative research is great for uncovering issues and explaining behavior, but a convenience sample cannot establish population-wide rates.

**10. Failing to update assumptions after learning.** If new findings are not fed back into the backlog, decision log, and acceptance criteria, the team may repeat the exact same mistake.

## 13. Applied Exercises

### Exercise A — Classify Statements

The team is building a course search feature. For each statement below, choose **known**, **assumption**, or **to explore**, and state the condition for classification:

1. “According to verified logs from last week, 230/1,000 search sessions returned an empty results page.”
2. “Users give up because the search algorithm lacks synonyms.”
3. “How many empty-result queries are actually caused by typos?”
4. “If keyword suggestions are added, the rate of users finding a suitable course will increase.”
5. “In staging tests with dataset X, p95 queries completed in under 300 ms.”

**Self-check hints:** (1) Known within that exact session set, time window, and verified definition; (2) causal assumption; (3) unknown to explore; (4) hypothesis/assumption needing verification; (5) known under test conditions, not yet representative of production.

### Exercise B — Design a Learning Cycle

Scenario: The Product Owner wants a course filter by skill level because they believe beginners cannot find suitable content.

Complete the following:

1. **Decision to make:** build the filter right away or test demand first?
2. **Known data:** what evidence already exists, who provided it, and within what scope?
3. **Risky assumptions:** do users actually struggle, do they understand skill-level labels, and is course tagging data reliable?
4. **Questions to explore:** how do beginners currently find courses, where do they get stuck, and what categorization makes sense to them?
5. **Small experiment:** observe users performing course-search tasks; test a filter prototype; audit course tagging data.
6. **Decision criteria:** what evidence will cause the team to continue building, pivot the approach, or postpone the feature?

There is no single template answer. A good solution must **state the boundaries of what is known**, have a testable hypothesis, and choose a discovery method reliable enough relative to the cost of being wrong.

## 14. Checklist for Every Development Cycle

Before committing to a feature, architectural change, or process improvement, the team can review:

- [ ] Which **specific decision** are we making?
- [ ] Are **observations**, **interpretations**, and **assumptions** separated in our reasoning?
- [ ] Does everything called “known” have a **source, scope, timestamp, and limitations**?
- [ ] Which assumption has the **largest consequence if wrong**?
- [ ] Has the unknown to explore been written as an **answerable question**?
- [ ] Is there a small, safe, and sufficiently informative way to verify before heavy investment?
- [ ] Were metrics, decision criteria, and side effects defined **before viewing results**?
- [ ] When disconfirming evidence appears, is the team ready to update its decision?
- [ ] Have results been reflected in the backlog, product quality, or workflow?

## 15. References and Next Steps

- [Manifesto for Agile Software Development](https://agilemanifesto.org/): foundational values on collaboration, working software, feedback, and adaptability.
- [The Scrum Guide](https://scrumguides.org/): empirical foundation of Scrum, the three pillars of transparency, inspection, and adaptation, and the relationship between Product Goal, Sprint Goal, and Increment.
- [The Kanban Guide](https://kanbanguides.org/): flow concepts, WIP, and basic metrics to test claims about work efficiency.

**Core takeaway:** Empirical thinking does not require the team to know everything before acting; it requires the team to **know clearly what it has verified, what it is assuming, and what it still needs to learn**. Every small value delivery, feedback cycle, and updated decision is an opportunity to turn uncertainty into good-enough knowledge for the next step.
