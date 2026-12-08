# Creating an Improvement Loop from Observation, Hypothesis, to Experiment

## 1. Why Does Agile Need a Verified Improvement Loop?

A team can hold a Retrospective after every Sprint, write down plenty of ideas, and still run into the exact same problems: Pull Requests waiting a long time for review, integration testing piling up at the end of the Sprint, many requirements getting blocked, and learners failing to complete course enrollment. The cause is not necessarily a lack of effort. It may be that the team stopped at **voicing opinions and deciding on solutions**, without checking whether those solutions actually work.

For example, in an online learning platform, a team notices:

- Many learners click the enrollment button twice because the feedback is unclear.
- Support staff frequently have to look up status on behalf of learners.
- The time from starting development to when an enrollment slice reaches Done is increasing.
- Some members think more staff are needed, while others think CI needs to be fixed.

If the team immediately hires people, changes technology, or adds meetings, they may be solving **an unverified hypothesis** instead of the real problem.

**A continuous improvement loop** is an iterative process:

1. Observe the state of work, the product, and user outcomes.
2. Describe the gap between the current state and the desired state.
3. Formulate a hypothesis about the cause or mechanism of improvement.
4. Choose a small, controlled experiment capable of generating learning.
5. Collect evidence and compare it against the initial prediction.
6. Decide whether to keep, adjust, revert, or test a different hypothesis.
7. Feed new understanding back into the way of working and continue observing.

In the **AGILE_DEVELOPMENT** module, this mindset connects Agile values—**early feedback, incremental product delivery, and continuous adaptation**—with practices around user stories, backlogs, Scrum, Kanban, XP, and workflow measurement.

> **Core message:** Improvement is not the number of ideas raised, meetings held, or new tools purchased. Improvement is **a change with evidence showing that the working system or user outcomes are better**, without causing unacceptable harm.

### 1.1. "Continuous" Does Not Mean Changing Everything Every Day

A learning loop can take a few hours when fixing a flaky test, a few days when reducing review waiting time, or several weeks when evaluating the effect of a learner-journey change. The right cadence depends on:

- How fast outcomes can be observed.
- The level of risk in experimenting.
- The size of the change.
- Cross-team dependencies.
- Enough cases to draw a cautious conclusion.
- Data, security, and safety obligations.

**Testing fast** does not mean **deciding hastily**. For behavior that could cause financial loss, data exposure, or safety impact, the team must apply commensurate verification safeguards and decision authority.

## 2. Overall Map: From Observation to Next Action

~~~mermaid
flowchart TD
    A["Observe real data and actual work"] --> B["Describe problem and desired state"]
    B --> C["State a testable hypothesis"]
    C --> D["Design a small, safe experiment"]
    D --> E["Execute and record results"]
    E --> F["Compare against prediction and guardrails"]
    F --> G{"What was learned?"}
    G -- "Evidence of improvement" --> H["Keep / standardize, continue monitoring"]
    G -- "No improvement or harmful" --> I["Revert / adjust"]
    G -- "Insufficient evidence" --> J["Collect more data / design another test"]
    H --> A
    I --> B
    J --> C
~~~

The diagram above is **a thinking and feedback loop**, not a sequential approval process. In practice, a team can revisit the problem definition as soon as they discover a metric does not measure what they thought.

### 2.1. Relation to PDCA and PDSA

**Plan–Do–Check–Act (PDCA)** is an improvement cycle commonly used in Lean:

| Step | Question | Evidence or Output |
| --- | --- | --- |
| **Plan** | What is the real problem, why is it suspected to happen, what will we try, and how will we measure it? | Current state, hypothesis, test plan, evaluation thresholds, and safety limits. |
| **Do** | How is the controlled experiment executed? | Test scope, start date, changes made, exceptions. |
| **Check** | Do observed results match the prediction? Are there side effects? | Data, qualitative feedback, risks, and uncertainty. |
| **Act** | Keep, standardize, modify, revert, or test next? | Reasoned decision, owner, next action. |

The **Plan–Do–Study–Act (PDSA)** variant emphasizes **Study—examining results and learning** rather than treating "Check" as a simple pass/fail checkmark. Both terms can help a team practice, as long as **actual results are compared against predictions before acting further**.

### 2.2. Relation to Build–Measure–Learn

In product discovery, a **Build–Measure–Learn** loop focuses on testing value or behavioral assumptions:

- **Build:** create a way to test an assumption, which may be a prototype, a small Increment, a UI experiment, or a service change.
- **Measure:** observe behavior/outcomes with an appropriate measurement.
- **Learn:** retain the hypothesis, adjust the approach, or change strategy.

You do not always need to write production software to learn something. You can use non-leading interviews, test prototypes with mock data, or analyze work history. However, if you need to verify technical correctness under real conditions, **a simulated demo is not enough**.

### 2.3. Two Loops Can Run in Parallel

| Improvement Loop | Question | Example |
| --- | --- | --- |
| **Product loop (outcome)** | Are users receiving better value? | Does adding status lookup reduce how many learners have to ask support? |
| **Process/flow loop** | Is the team producing value reliably with less waiting and rework? | Do WIP limits and early reviews reduce cycle time without increasing defects? |

The two loops are related but **not identical**. A team can optimize ticket completion speed while still building a feature few people use. Conversely, a high-demand product can still suffer frequent incidents because operational quality is insufficient.

## 3. Observation: Start with Evidence Rather Than a Favorite Solution

### 3.1. What Can Be Observed?

A good observation combines multiple sources:

| Source | Questions It Helps Answer | Agile Example |
| --- | --- | --- |
| **Kanban board / Sprint Backlog** | Where is work sitting, what is blocked, is there too much unfinished work? | Three PBIs sit in Verify for several days. |
| **CI and code review traces** | How are builds, tests, merges, or reviews causing waiting/rework? | PRs waiting for review account for most of the elapsed time. |
| **Flow metrics** | How are cycle time, throughput, WIP, and work item age shifting? | The oldest items all depend on the integration environment. |
| **Product/operational metrics** | Are users completing tasks; are there data errors, security issues, or incidents? | Many requests time out even though the DB committed successfully. |
| **Support feedback** | What recurring issues are users asking help for? | Learners ask "Did my enrollment succeed?". |
| **User interviews/observation** | What do they actually do and understand? | Learners think the button did not respond and click again. |
| **Conversations with practitioners** | Which decisions or dependencies cause friction not yet shown by quantitative data? | Testers wait for safe data provisioning. |
| **Incidents and postmortems** | What conditions contributed to errors or delayed detection? | Alerts lack consistent data signals. |

A single metric rarely reveals the cause. **Rising cycle time** could stem from larger items, high WIP, broken test environments, slow reviews, or a raised Definition of Done. Observation helps raise questions; it does not automatically prove causal conclusions.

### 3.2. Gemba: See Work Where It Actually Happens

In Lean, *gemba* reminds the team to go to the place where work and value are actually created. In software, this can mean:

- Watching a learner attempt enrollment in an authorized environment.
- Observing a support agent handle a ticket using protected data.
- Looking at CI traces and review queues together with Developers.
- Following one PBI from the moment work starts until it meets Done criteria.
- Reading incident-response signals together with operations.

**Gemba is not supervisory policing to find individual fault.** The goal is to understand the actual situation, what practitioners need, and where improvement opportunities lie. Access permissions, participant consent, and data privacy must be respected.

### 3.3. Distinguishing Facts, Interpretations, and Hypotheses

| Level | Example | How to Record |
| --- | --- | --- |
| **Observed fact** | "In the last 12 PRs, 7 PRs waited for a reviewer more than one working day." | State sample, measurement window, and calculation rule. |
| **Initial interpretation** | "Review may be a bottleneck." | Note clearly as an assessment, not a proven cause. |
| **Mechanism hypothesis** | "Having only one reviewer with approval rights creates a queue." | Specify what evidence could confirm or refute it. |
| **Proposed experiment** | "Designate a backup reviewer and select small PRs for early review." | Bound scope, measure impact, watch quality risks. |

Saying "people lack proactivity" is not a good problem description because it is **hard to verify and invites blame**. Saying "PRs are ready for review but wait a median of 28 hours over the past two weeks" is far more concrete.

### 3.4. Qualitative Observations Are No Less Valuable

Comments like **"I'm afraid to report a red test for fear of delaying the Sprint"** or **"The success message is ambiguous"** can be critical signals not yet reflected in metrics. The team should record the source and context, avoiding turning one response into a universal truth for everyone.

It helps to combine:

- **Quantitative data** to see the size or trend of a problem.
- **Qualitative data** to understand mechanisms, context, and unintended effects.
- **Reality checks** through observation, testing, documentation, or relevant logs.

Especially in small teams, sample sizes are small, so strong statistical claims should be avoided when observations are insufficient.

## 4. Defining the Problem and Target State

### 4.1. From Vague Symptoms to a Clear Gap

A statement like **"the process is slow"** can be clarified using five questions:

1. **Who** is affected: learners, the development team, support, or multiple teams?
2. **Under what circumstances** does the problem appear?
3. What evidence exists for the **current state**?
4. What is the **desired state**, and what value does it serve?
5. **Which boundaries must not be traded off:** DoD, security, privacy, data integrity, or team health?

Example:

> Over the past three weeks, 8 of 14 started PBIs had to wait more than two working days for integration testing. This waiting left the team with few Increments meeting DoD before Sprint Review. We want to reduce waiting time in Verify for comparable slices, **without** skipping mandatory tests or pushing defects to production.

This describes the **problem**, without asserting a cause or solution yet.

### 4.2. Distinguishing Improvement Goals from Interventions

| Statement | Category | Note |
| --- | --- | --- |
| "Install another test management tool." | Solution/activity. | Unknown whether it addresses any bottleneck. |
| "Reduce PBI wait time in Verify without increasing post-release defects." | Desired outcome. | Measurable and allows trade-off discussion. |
| "Every member must open two PRs per day." | Individual activity quota. | Easily drives artificial PRs that do not represent value. |
| "Learners can verify enrollment status themselves when network feedback is lost." | Product outcome. | Focuses on needed user behavior. |
| "Hold two more meetings per week." | Proposed solution. | May increase interruptions if lack of discussion is not the cause. |

A good goal does not always start with an exact number. A team can begin with **a desired direction and a plan to establish baseline data**. Do not invent arbitrary thresholds just to make a goal look "SMART".

### 4.3. Recording the Problem Before Root-Cause Analysis

~~~text
Problem ID: IMP-EXAMPLE-01
Value journey: learner self-enrollment in a free course
Affected groups: learners, support, and Developers
Symptom: many reports of "unclear whether enrollment succeeded"
Known current state: rate of tickets on the same topic during observation window
Unknowns: how many requests committed but lost the response?
Desired state: learner knows true status after retry/timeout
Boundaries: no duplicate enrollments created; no learner data exposure
Co-analyzers: PO, Developers, testing, support, operations
Evidence sources: sanitized tickets, authorized logs,
                  task walkthrough with consenting users
~~~

This is an **illustrative template**, not a ticket logged in a real system. Recording **"unknowns"** is important because it keeps the team from treating assumptions as facts.

## 5. Analyzing Causes: Finding Mechanisms Rather Than Someone to Blame

### 5.1. A Symptom Can Have Multiple Causes

A PBI waiting a long time does not necessarily mean "developers are slow":

~~~mermaid
flowchart TD
    A["PBI waits long in Verify"] --> B["Test environment not ready"]
    A --> C["Only one person has review rights"]
    A --> D["Hard-to-reproduce / flaky tests"]
    A --> E["Slice too large or API dependencies"]
    A --> F["Unclear requirements / rework"]
    A --> G["High WIP / frequent context switching"]
~~~

The diagram is a **map of possibilities to investigate**, not proof of which cause actually occurred. To choose a countermeasure, the team must verify with appropriate data.

### 5.2. Five Whys and Its Limits

**Five Whys** is a way of repeatedly asking why, moving from a symptom toward underlying conditions. There is no rule requiring exactly five iterations; complex systems usually have **multiple concurrent causes**, so do not force a single "root cause."

Example hypotheses for integration testing happening late:

| Question | Hypothesis to Verify |
| --- | --- |
| Why are API bugs discovered at the end of the Sprint? | Components are only integrated after each layer is "finished." |
| Why are they integrated late? | The backlog is split by backend–frontend–QA instead of vertical slices. |
| Why is it split that way? | The team forecasts by separate specialist capacity and does not clarify integration behavior upfront. |
| Why isn't it discussed upfront? | Refinement sessions include few testers or API counterparts. |
| Why wasn't the issue spotted earlier? | Flow metrics do not distinguish active work time from waiting-for-integration time. |

This is **not a conclusion**. The team needs to examine PR history, PBIs, environments, Done conditions, and interview practitioners to verify the links.

### 5.3. Cause-and-Effect Diagrams and Multi-Factor Systems

For complex issues, a team can group hypotheses by:

- **Product rules:** acceptance criteria, scope, and decision rights.
- **Design/architecture:** coupling, API contracts, concurrency, data.
- **Engineering:** CI, tests, reviews, environments, configuration.
- **Workflow:** WIP, dependencies, batch size, state-transition policies.
- **People and communication:** skills, ability to ask for help, how information is shared.
- **Organization:** shifting priorities, approval lead time, access rights.
- **Users and context:** load, actual behavior, and market assumptions.

Do not use that list to launch an endless investigation. Pick **a few hypotheses backed by initial evidence and testability**, while protecting against major risks.

### 5.4. Avoiding Blame-Oriented Conclusions

| Defensive Conclusion | More Useful Question |
| --- | --- |
| "QA is slow so the Sprint failed." | "What is Verify waiting on, and can verification start earlier?" |
| "Devs refuse to write tests." | "What in our DoD, time allocation, environment, and skills keeps tests from being written?" |
| "The PO keeps changing requirements." | "Which parts clarify existing commitments vs. change scope, and how are priority decisions made?" |
| "Support sends tickets with missing info." | "What ticket template/tool helps capture the right evidence without collecting sensitive data?" |
| "Users double-click and corrupt data." | "Why isn't the system safe against predictable repeated actions?" |

Respecting people and fostering **psychological safety** help those who spot problems speak up early. That does not erase professional accountability or the duty to fix bugs: every action still needs an owner and verifiable outcomes.

## 6. Building a Falsifiable Hypothesis

### 6.1. Hypothesis vs. Solution

A good hypothesis describes **a testable mechanism**. For example:

> We believe PBIs wait long in Verify **because components are only integrated at the end**, so if the team splits smaller slices and runs integration tests early, Verify waiting time will decrease, provided mandatory testing steps are not skipped.

Components of the hypothesis:

1. **Problem:** high Verify waiting time.
2. **Suspected mechanism:** late integration creates bunched defects and queues.
3. **Trial change:** split smaller slices, integrate/check early.
4. **Prediction:** waiting time in Verify drops.
5. **Safety conditions:** post-release defects and DoD do not degrade.

Saying "We should buy tool X" is not a complete hypothesis. It only states an action; **it does not say why the action helps or what evidence would make the team change its mind**.

### 6.2. Practical Hypothesis Template

~~~text
We observe:
  [measured or verified phenomenon] within [scope, timeframe].

We hypothesize the cause/mechanism:
  [explanation that could be wrong].

If we try:
  [a specific change, within a clear scope and timeframe],

then we predict:
  [which signal or outcome will move in which direction],

because:
  [expected mechanism of impact].

We will use:
  [primary metric, definition, baseline, comparison method],

and protect:
  [guardrails such as DoD, data errors, safety, workload].

If we do not see [prediction] or a guardrail is violated,
  we will [revisit hypothesis / revert / change experiment].
~~~

### 6.3. Three Agile Hypothesis Examples

| Situation | Testable Hypothesis | Primary Signal | Guardrail |
| --- | --- | --- | --- |
| PRs wait long for review | Having a backup reviewer will reduce wait time when the primary reviewer is busy. | Time from "ready for review" to useful review. | Post-merge defects, review quality, reviewer load. |
| Enrollment timeouts drive support calls | Providing a way to check true status after timeout will reduce support inquiries. | Rate of learners verifying status without opening a ticket. | Duplicate enrollments, data exposure, wrong status. |
| Unfinished PBIs piling up | Reducing WIP and focusing on finishing will lower work item age of waiting items. | Work item age, cycle time by work type. | Throughput, defects, workload, urgent work. |

**The mechanism must be plausible, not yet assumed true.** If the predicted change does not occur, the team needs to learn what was wrong: the mechanism, implementation, measurement, or context.

### 6.4. What Makes a Hypothesis Falsifiable?

A hypothesis like **"a new tool will make the team better"** is hard to refute because "better" is undefined. A better hypothesis:

> Over four weeks for comparable PRs, adding a backup reviewer and posting review requests in a shared channel will **reduce median review wait time compared to the baseline period**; if wait time does not change or post-merge defects rise, the team will revisit the solution.

The team must also acknowledge if **data is too sparse** or PR types differ across periods, making conclusions insufficient. "No evidence of improvement" differs from "proven ineffective in all circumstances."

## 7. Designing a Small Experiment That Still Produces Learning

### 7.1. Choosing the Smallest Observable Change

The **smallest useful experiment** is not necessarily the change with the fewest lines of code. It is an experiment **small enough to limit risk, clear enough to observe results, and relevant enough to test the hypothesis**.

For instance, to reduce review waiting time, the team does not need to overhaul the entire source-control system. They can:

- Trial a backup reviewer for one PR category.
- Keep PR sizes small via a quality working agreement rather than a rigid line-count rule.
- Open draft PRs early for changes with multiple dependencies.
- Set aside a short window to handle waiting reviews without increasing overtime.

Each experiment should have **an owner, scope, start–end dates, baseline data, measurement method, and stop/adjust conditions**.

### 7.2. Prioritizing Reversibility and Bounded Impact

| Experiment | Reversibility | What Needs Control |
| --- | --- | --- |
| Changing how blocked tags are applied on the board | Usually easy to reverse. | Team must share the same policy; measure consistently. |
| Adding a backup reviewer | Relatively easy to adjust. | Backup has sufficient expertise, no rubber-stamping. |
| Limiting WIP in one step | Can be adjusted after the trial. | Do not bypass urgent work or hide WIP. |
| Testing status notifications on a trial group | Can use appropriate rollout/flags. | Access control, measurement, UX, and rollback. |
| Changing production transactions or schema | Hard to reverse, affects data. | Verification, migration, permissions, and recovery plan. |
| Testing on life-safety systems | Can cause unacceptable harm. | Never replace safety processes with ad-hoc experiments; follow domain standards and authority. |

**Agile experimentation is not a license to test dangerous things on real users.** Security, data, compliance, and mandatory Definition of Done obligations must be preserved.

### 7.3. Agree on Seven Items Before Testing

1. **Problem and affected parties.**
2. **Mechanism hypothesis and specific prediction.**
3. **Trial change, scope, and executors.**
4. **Comparison method** against baseline, comparable group, or initial conditions.
5. **Primary metric** and how it is collected/read.
6. **Guardrails** along with stop conditions, decision rights, and rollback plan.
7. **When and who** reviews evidence to decide the next step.

No long document is needed for a small change. A clear experiment card may suffice; high-risk changes may require more detailed design and approval.

### 7.4. Experiments Without Numbers Can Still Teach—If Evidence Is Clear

For communication issues, a team can try a three-perspective clarification session (*Three Amigos*) and observe:

- Were previously unasked business questions uncovered?
- What examples were added before coding?
- Did participants share the same understanding of the expected outcome?
- In subsequent PBIs, did rework caused by misunderstandings decrease?

This is **combined qualitative and quantitative evidence**, without assuming everything must become a number. However, do not conclude a solution "succeeded" merely because people enjoyed the meeting if there is no sign the chosen problem improved.

## 8. Measuring Experiments: Outcome, Flow, and Guardrails

### 8.1. Three Distinct Measurement Layers

| Measurement Layer | Question | Example |
| --- | --- | --- |
| **Activity/output** | What did we do or produce? | Held two refinement sessions; added four integration tests. |
| **Process/flow** | Is the workflow running better? | Reduced Verify wait time, fewer aging items, stable WIP. |
| **Product outcome** | Are users getting better value? | Learners verify enrollment themselves and need support less often. |

An experiment to reduce review waiting has **flow** as its primary metric, yet still needs quality guardrails. An experiment improving a status screen has **outcome** as its primary metric, yet still needs data-consistency and access-control guardrails.

**Adding more tests** does not automatically prove risk dropped. **Shipping a feature** does not automatically prove users achieved an outcome. The measurement layers do not substitute for one another.

### 8.2. Common Flow Metrics

If the team uses Kanban or workflow measurements:

- **Work in Progress (WIP):** number of items started but not yet finished at a point in time.
- **Cycle time:** time from Started to Finished for completed items, under a shared definition.
- **Work item age:** time from Started to the present for items still in progress.
- **Throughput:** number of items Finished within a defined period.

For example, a team completes 12 items in two weeks. The illustrative **throughput** is **6 items/week** assuming both weeks are measured comparably. This **does not say items have equal size or value**; ticket counts should not be used to compare individual productivity or force artificial splitting.

### 8.3. Measurement Points Must Remain Consistent

Suppose "Finished" previously meant code merged; after an improvement, "Finished" means an Increment integrated, verified, and meeting DoD. **Before/after cycle time cannot be compared directly** because the endpoint changed.

Before using a metric, the team should record:

~~~text
Metric name: Cycle time for completed PBIs
Started: time Developers begin implementing the PBI
Finished: time the PBI satisfies the published completion policy
Unit: calendar days (or working days; pick one and keep consistent)
Scope: PBIs for the free-enrollment flow
Exclusions: exclude only by published rules, do not drop bad items
Source: state transition history on the work board
Review cadence: aligned with the team's retro/flow review cadence
~~~

### 8.4. Baseline and Comparison

A **baseline** is the current reference state, specifying **time period, subjects, rules, and conditions**. Measuring only after a change can trick a team into thinking an outcome is "good" without knowing where they started.

Hypothetical example:

| Period | Eligible PBIs in Sample | Median Cycle Time | Post-Handoff Defects |
| --- | ---: | ---: | ---: |
| Two weeks before trial | 10 | 8 days | 1 |
| Two weeks trialing lower WIP policy | 11 | 6 days | 1 |

There is a **signal** that completion time dropped and observed defects did not rise in the sample, yet it is **insufficient to attribute the entire effect to the WIP limit**: work types, participants, leave, dependencies, and randomness may differ. A small sample does not prove a policy will work forever.

### 8.5. Guardrail Metrics: Improving One Thing Without Harming Another

| Primary Metric to Improve | Guardrails to Watch |
| --- | --- |
| Reduce review time | Post-merge defects, review quality, reviewer overtime. |
| Increase self-enrollment rate | Duplicate/over-capacity enrollments, complaints, privacy. |
| Reduce cycle time | DoD, rework, post-release defects, interruption levels. |
| Reduce CI runtime | Missed regression defects, flaky tests, mandatory tests still running. |
| Increase throughput | Actual value, WIP, defects, and team sustainability. |
| Reduce support tickets | Task completion rate, user drop-off, defect severity. |

An experiment that **reduces cycle time while sharply increasing serious data errors** cannot be declared a success based on speed alone.

### 8.6. Do Not Use a Number to Judge People

Numbers such as story points, commits, PR counts, bugs found, or Done tickets can be skewed by task splitting and complexity, and do not directly represent individual ability. When metrics become rewards or punishments, people naturally **optimize the number rather than the system**.

The goal of measurement here is **understanding flow, testing hypotheses, and improving value**, not ranking team members.

### 8.7. Little's Law: Relationship Between WIP, Throughput, and Time

In a relatively stable flow system satisfying applicable assumptions, **Little's Law** relates average work in progress, throughput rate, and average time in the system:

\[
\overline{\text{WIP}}\approx
\text{Throughput rate}\times\overline{\text{Cycle time}}.
\]

As an illustrative example, if a workflow is **stable** with an average of 6 items in progress and an average completion rate of 3 items/week, the approximate average time in the workflow is:

\[
\overline{\text{Cycle time}}\approx\frac{6}{3}=2\ \text{weeks}.
\]

This is **not a guaranteed forecasting formula for a short Sprint** when the backlog shifts suddenly, item counting differs, WIP/throughput is unstable, or data is insufficient. Nor does it imply that halving WIP automatically halves cycle time in exact proportion; real mechanisms are also affected by bottlenecks, dependencies, and quality.

## 9. Designing Credible Comparisons: Baseline, Scope, and Confounders

### 9.1. Before–After Is a Starting Point, Not Absolute Causal Proof

A team trials a backup reviewer and sees faster reviews than the week before. The result may relate to the intervention, or it could be because:

- The trial week mostly had small PRs.
- The primary reviewer was no longer on leave.
- An urgent project ended, reducing PR arrivals in the queue.
- The pipeline was fixed simultaneously, reducing reviewer wait time.
- The rule for "ready for review" changed.
- The team lowered review standards to go faster.

Such concurrent influencing factors are collectively called **confounders** when they can distort how results are interpreted.

Therefore, accurate reporting separates:

1. **What was observed:** wait time decreased under the agreed measurement.
2. **What the team thinks may explain it:** backup reviewers helped shrink the queue.
3. **What remains uncertain:** sample size, work types, and other changes.
4. **What to do next:** run the trial longer, compare similar cases, or check the mechanism directly.

**Correlation does not prove causation.** Still, to avoid jumping to conclusions, a team does not need to wait for a perfect experiment for every small, low-risk improvement.

### 9.2. Ways to Create Comparisons When Appropriate

| Observation / Trial Method | When Useful | Limitations |
| --- | --- | --- |
| **Before–after comparison** | Small workflow, reversible change. | Affected by time trends, work types, seasonality. |
| **Multi-point observation (run chart)** | Continuous data available; want to inspect trends and variation. | Does not eliminate all concurrent causes. |
| **Comparable control group** | Sufficiently similar teams/streams without creating unfairness. | Differences between teams can confound results. |
| **Appropriately grouped A/B test** | Testing product experiences with permitted user volume, data, and rights. | Requires measurement design, grouping, quality, ethics, and impact control. |
| **Direct interviews/observation** | Want to understand behavioral causes or unmeasured issues. | Sampling and question wording may introduce bias. |
| **Reproducible technical test** | Testing bugs, CI, or data limits under clear conditions. | Test environment may differ from production. |

**Do not A/B test everything:** for certain security mechanisms or integrity controls, there is no question of deliberately leaving a user group "unprotected" just to create a control group. Experiments must respect privacy, safety obligations, and product policies.

### 9.3. When to Be Careful About Sample Size?

A small Sprint with 5 PBIs can yield useful insights, yet offers little power to confirm a stable effect. Specifically:

- One large item can sharply raise mean cycle time.
- Rare defect rates can swing wildly from 0 to 1 or 2.
- An isolated network outage can make a trial day atypical.
- A satisfaction survey of three people does not represent the entire user base.

When a decision carries high consequences, the team needs **stronger evidence**, appropriate expert review, adequate observation time, and risk controls. Do not fabricate **statistical significance, p-values, or standard sample sizes** without proper analytical design.

### 9.4. Trial Cycles Must Be Long Enough for Results to Appear

An **early-integration** experiment can measure CI feedback within days, whereas post-release defects require time with real users. A learner onboarding improvement may need several enrollment waves to observe.

Thus, the plan should identify:

- **Leading indicator:** signals that appear quickly, such as review wait time or rate of users finding the status page.
- **Lagging indicator:** final outcomes needing time, such as post-release defects or support demand.
- **Real-time guardrails:** risks requiring immediate reaction, such as duplicate enrollments, data leaks, or mandatory CI tests being disabled.

Never keep a dangerous experiment running just to "get enough sample." If a critical guardrail is breached, act according to policy immediately.

## 10. Running the Experiment and Recording What Actually Happened

### 10.1. A Plan Is Only Useful If Reality Is Recorded

When starting an experiment, keep a short record:

~~~text
Experiment ID: IMP-EXAMPLE-02
Problem: high review waiting time on small API change PRs
Hypothesis: backup reviewer reduces wait time when primary reviewer is busy
Change: add 1 qualified backup reviewer, review against shared criteria
Scope: internal API change PRs, excluding high-level security changes
Start date / expected check: two-week trial
Baseline: time from "ready" to useful review over the prior two weeks
Primary metric: review waiting time using the same measurement rule
Guardrails: post-merge defects, review quality, load and overtime
Owner: experiment coordinator agreed by the team
Stop condition: mandatory review controls fail or risk increases
Post-trial decision: keep / adjust / revert / observe longer
~~~

During the trial, record **deviations from plan**:

- Backup review only operated for one week because the assignee was on leave.
- Some PRs stalled due to environment failures, not waiting on reviewers.
- Review quality criteria changed due to a new policy.
- The team had a major incident that disrupted normal work.

Without recording these changes, the team may compare a plan on paper against data from **a different real-world experiment**.

### 10.2. Avoid Changing the Metric After Seeing Results

A common mistake is choosing **review waiting time** beforehand, then when it does not improve, reporting only **number of messages in the review channel** because that count rose.

If there is a valid reason to change a metric, it can be updated, provided you record:

- Why the original metric was unsuitable.
- When the definition changed.
- Where before/after results are no longer directly comparable.
- Which data remains useful for the next decision.

**Learning more from data is right; picking a new metric after seeing results just to claim success is wrong.**

### 10.3. A Small Data Table with Context

| Week | Completed PBIs in Scope | Median Cycle Time | Highest In-Progress Work Item Age | Notable Events |
| --- | ---: | ---: | ---: | --- |
| Baseline 1 | 6 | 8 days | 13 days | Test environment disrupted once. |
| Baseline 2 | 5 | 9 days | 15 days | One PBI depended on an external team's API. |
| Trial 1 | 6 | 7 days | 11 days | Reduced WIP; one person took two days off. |

This is **illustrative data**. It helps discuss trends, but is not enough to claim "reducing WIP definitely causes a 3-day reduction." You must inspect **similarity among PBIs**, quality, and changing conditions over time.

## 11. Learning from Results: Keep, Adapt, Revert, or Test Next

### 11.1. Four Useful Decision Directions

| Result | Potentially Appropriate Decision | Why |
| --- | --- | --- |
| Primary signal improves, guardrails hold, data is trustworthy within scope | **Keep / standardize with monitoring** | Intervention looks helpful; still check after scaling. |
| Local benefit exists, but risks/side effects are unacceptable | **Adjust or narrow scope** | Do not trade mandatory quality to keep one metric looking good. |
| No benefit seen and cost/side effects are unjustified | **Revert / pick a different solution** | Data does not support continuing as is. |
| Insufficient data or experiment disrupted | **Collect more evidence / redesign test** | Cannot yet conclude whether it works or not. |

This is **not an automated algorithm**. For safety and legal obligations, decisions must follow professional authority and process. A serious violation may require immediate stoppage even if the primary metric looks great.

### 11.2. Experiment Conclusion Template

~~~text
Observed results:
  [measured values, sample, timeframe, definitions, and qualitative feedback]

Compared to hypothesis:
  [what held, what did not, what remains unknown]

Confounders or limitations:
  [work types, other changes, sample size, measurement, missing data]

Guardrails:
  [did quality/privacy/workload/risk hold?]

Decision:
  [keep / adjust / revert / test further]

Rationale:
  [relevant evidence, without over-interpreting]

Next actions:
  [owner, specific steps, when to re-check]
~~~

### 11.3. Experiment Failure Does Not Mean Team Failure

Suppose a team believes adding a daily meeting reduces waiting. After two weeks, review waiting has not changed, while total interruption time rose. That can still be **a valuable experiment**, because the team refuted a hypothesis and avoided prolonging a wasteful activity.

What should be encouraged:

- Honestly recording what was observed.
- Not altering numbers or criteria to "score an achievement."
- Learning which mechanism was wrong.
- Proposing a narrower follow-up experiment.
- Removing unhelpful activities.

However, **acceptable failure in a controlled experiment** does not mean careless experimentation on users or skipping mandatory controls.

### 11.4. Standardizing Is Not Freezing the Process

When a change has useful evidence, the team can update:

- **Working agreement** on review timing and backup support.
- **Definition of Workflow** and Kanban WIP policies.
- **Definition of Done** or required tests, if aligned with organizational responsibilities and standards.
- **Runbooks/CI** or ticket templates that surface defects early.
- **Backlog/refinement policy** for recurring risks.

Afterward, monitor whether the change remains effective as **work types, people, risks, or scale** shift. Continuous improvement does not mean creating a permanent process that is never revisited.

## 12. End-to-End Case A: Improving Experience After Enrollment Timeout

### 12.1. Initial Problem

A team building an online learning platform created a free-course enrollment flow. After release, support logged many requests asking **"Did my enrollment go through?"**. The team suspected learners hit timeouts and could not tell the real status.

These are **hypothetical scenarios and figures for learning**, not real product data.

During a baseline period:

- **2,000 learners** performed at least one enrollment action within the measurement scope.
- **80 tickets** were filed about enrollment status, under a rule avoiding duplicate counts for the same incident.
- In several user-observation sessions, learners saw a network error and tried resubmitting.
- The system had happy-path tests but lacked comprehensive verification for lost responses after DB commit.

The initial descriptive ticket rate is:

\[
\frac{80}{2.000}\times100\%=4\%.
\]

This is a **ticket rate over learners performing the action**, not necessarily the probability a learner hits a bug: one learner can open multiple tickets, support channels may miss some cases, and the sample definition must stay consistent.

### 12.2. Describing the Improvement Gap

> Learners need to know their exact enrollment status when a connection fails. Currently, many must contact support or retry blindly. We want more learners to **verify true status themselves**, reducing support demand, while **creating no duplicate enrollments, no data exposure, and no false messages**.

The **"no duplicate enrollments / no data exposure"** clause is a mandatory quality boundary, not an optional metric to sacrifice for self-service rates.

### 12.3. Observations and Hypothesis

The team gathered evidence from support, UI inspection, and authorized logs:

1. Users saw "Unsuccessful" on client timeout, even when the request may have committed.
2. The UI had no step to check true status before suggesting a retry.
3. The team did not clearly distinguish **not saved** from **response not received**.
4. Some tickets shared the symptom, though not enough to claim every case came from timeouts.

Hypothesis:

> If we add **a way to view true enrollment status after timeout** and replace ambiguous messages with safe guidance, learners will verify status without filing support requests; the status-ticket rate will drop compared to baseline across comparable user groups, **without increasing** duplicate-enrollment or authorization errors.

### 12.4. Experiment Design

| Component | Illustrative Plan |
| --- | --- |
| **Target group** | An eligible trial group of learners, selected via an appropriate mechanism with privacy protected. |
| **Change** | UI distinguishes timeout from confirmed failure, providing authorized true-status lookup. |
| **Technical verification** | Duplicate-request tests, DB transactions, authorization, network-error scenarios. |
| **Primary metric** | Status-ticket rate per learner performing in-scope actions, using the same counting rule. |
| **Supporting signals** | Self-verification success, user comprehension of messages, retry counts. |
| **Guardrails** | No duplicate or over-capacity enrollments caused by the trial, no data leaks, no rise in severe incidents. |
| **Review cadence** | Across enrollment waves with adequate user volume; do not force conclusions after a few actions. |
| **Stop condition** | Any serious sign of data corruption or unauthorized access triggers policy response. |

Before rollout, the team must meet **DoD and release criteria**. Never use production users as test subjects for an unsafe write mechanism.

### 12.5. Product Acceptance Examples

~~~gherkin
Feature: Self-check enrollment status after connection loss

  Scenario: Enrollment saved but network response lost
    Given learner A is logged in
    And A has an active enrollment for course X
    And the response from the previous enrollment action did not reach the browser
    When A checks their enrollment status for course X
    Then A sees the confirmed status from the system
    And checking status does not create a new enrollment record

  Scenario: No active enrollment exists
    Given A does not have an active enrollment for course X
    When A checks their enrollment status
    Then A does not receive a false success message
    And the system does not automatically create an enrollment just from looking up status

  Scenario: Another person tries to read private status
    Given B is not authorized to read A's enrollments
    When B requests to look up A's enrollment
    Then the system denies access

  Scenario: Resubmitting request after timeout
    Given A's initial enrollment request was validly saved
    When A resubmits the enrollment request for the same course under system policy
    Then no duplicate active enrollment is created for A
    And A knows the accurate final status
~~~

Gherkin describes **behavior to verify**, and is not automatically an automated test. Developers must connect scenarios to tests, data, environments, and proper idempotency/authorization design.

### 12.6. Observing Results and Avoiding Over-Inference

Suppose after a trial period there are **2,100 learners** performing in-scope actions and **60 tickets** on the same topic:

\[
\frac{60}{2.100}\times100\%\approx2{,}86\%.
\]

The observed rate dropped from about **4% to 2.86%**, i.e., **1.14 percentage points**. This is a **good signal for further investigation**, not absolute proof that the UI change caused the entire drop. The team should check:

- Did both periods use the same ticket-logging and learner-counting rules?
- Did courses have comparable capacity, network conditions, load, and user behavior?
- Were there other incidents or API changes during the trial?
- Did people who did not open tickets actually succeed, or give up?
- Were guardrails on duplicate data and authorization verified?
- Was the impact on support and system latency acceptable?

If evidence is sufficiently credible within scope, the team can **keep and expand under control**, continuing post-rollout monitoring. If many unclear-status cases remain, they can test improvements to messaging, lookup flow, or backend handling.

### 12.7. Key Takeaway

Benefits came from more than adding one screen. The team had to improve **true status lookup, network-error tests, support docs, data observability, and feedback collection**. That is value-loop improvement, not just a UI output.

## 13. Case B: Reducing WIP to Improve Completion in Kanban

### 13.1. Observation

A development team has four columns: **Ready → Developing → Verify → Done**. They see many cards started while Verify stays congested. Members keep pulling new cards because "nobody wants to be idle."

Over three weeks, hypothetical signs show:

- WIP across Developing + Verify is chronically high.
- Blocked items do not have causes recorded.
- The oldest items wait on test environments or reviewers.
- Throughput does not rise proportionally with open items.

**Hypothesis:** if unfinished work is capped and finishing waiting items is prioritized, cycle time and work item age will improve because queues and context switching drop.

### 13.2. Trial Design

1. Clearly define **Started** when an item enters Developing and **Finished** when it satisfies Done conditions.
2. Trial a WIP limit of **3** across Developing + Verify for an observable window, down from prior high WIP.
3. When the zone is full, members do not pull new tasks; first check whether they can help test, review, or unblock.
4. Use blocked signals, work item age, and dependency causes to prioritize help.
5. Preserve Done, testing, and quality criteria; never move cards to Done prematurely.
6. Track throughput, cycle time, age of open items, defects, and workload; review after the trial.

**WIP limit = 3** is purely illustrative, not a Kanban standard for every team. The right level depends on capacity, work breakdown, and workflow; do not enforce one number across all services.

### 13.3. Hypothetical Results

| Observation Period | Items Finished | Median Cycle Time | Max Open Work Item Age | Post-Release Defects |
| --- | ---: | ---: | ---: | ---: |
| Baseline (3 weeks) | 18 | 9 days | 17 days | 2 |
| Trial (3 weeks) | 19 | 6 days | 11 days | 2 |

Results suggest flow **completed more steadily**, yet many questions remain:

- Were the two item sets comparable in size and risk?
- Were very large items still unfinished and thus absent from median cycle time?
- Was actual WIP truly kept within the limit?
- Did urgent work cut in, and was it counted transparently?
- Is three weeks of data enough for stable forecasting?
- Were any quality conditions skipped to boost throughput?

**Work item age of unfinished items** prevents the mistake of looking only at Finished items while ignoring aging queues. If a backlog item keeps aging, the team must resolve its blocker rather than chasing a pretty median.

### 13.4. When the Hypothesis Is Wrong

If WIP is capped yet items still wait because **the continuous integration environment is broken**, lowering WIP alone may leave the team with fewer open items without speeding up delivery. The next experiment should then target **environment/test stability and coordination barriers**, rather than arbitrarily raising WIP or blaming laziness.

Kanban is helpful because it makes flow state **visible** and lets teams test policies evolutionarily.

## 14. Case C: Improving CI Feedback Without Weakening Testing

### 14.1. Observation

A team uses short-lived Git branches and CI, yet each push waits 35 minutes for results. Developers often start new changes while waiting; by the time a test goes red, they have switched contexts.

Possible hypotheses include:

- Too many slow tests run sequentially.
- Environments are rebuilt every time even when safe optimization is possible.
- Some integration tests share data, causing flakiness.
- CI runners frequently queue before starting.

**Do not start by concluding "remove integration tests,"** as that may make mainline green fast while letting data bugs slip through.

### 14.2. Small Experiment with Guardrails

Hypothesis:

> If fast unit tests and static checks run early while independent integration test groups run in parallel with isolated data, the team will get needed feedback faster **while still executing all mandatory pre-merge checks**.

Plan:

| Item | Content |
| --- | --- |
| **Change** | Tier tests, parallelize independent jobs, improve data setup. |
| **Scope** | CI for the enrollment module; grant no extra production rights to runners. |
| **Primary metric** | Time from push to required check results. |
| **Supporting metrics** | Runner queue wait, flaky rate, red mainline rate, review wait. |
| **Guardrails** | Do not drop concurrency/idempotency/authz tests; do not increase post-merge defects. |
| **Evidence** | Multiple PR and integration runs, verifying all jobs ran. |

Illustrative data: median mandatory check runtime drops **35 → 18 minutes**. This is a feedback-time improvement **given the same check suite and measurement conditions**; it does not by itself prove overall product quality improved.

### 14.3. What Else to Try If Further Optimization Is Needed?

- Compare **runner wait time** against **test execution time**.
- Reduce dependency re-downloads with safe caching and reproducibility checks.
- Partition tests by risk type and required feedback speed without deleting critical tests.
- Fix flaky tests at their cause instead of rerunning until green.
- Improve contract tests and data tests capable of catching conflicts early.
- Consider merge queues or speculative integration checks when many PRs land concurrently.

Teams should evaluate **both CI speed and CI reliability**. A pipeline that reports very quickly while missing critical bugs drives up post-release fix costs.

## 15. Lean, Kaizen, Toyota Kata, and A3 Deepen the Improvement Loop

### 15.1. Kaizen Does Not Mean Holding Lots of Meetings

In Lean thinking, **Kaizen** emphasizes continuous improvement through understanding actual work, seeing problems, and making learning-based changes. It is tied to **respect for people**: practitioners, users, support, and operations must be able to raise issues and participate in solving them.

A retrospective generating 25 proposals without owners, experiments, or effect checks **has not created an improvement loop**. Conversely, a small change that reduces defects and is properly measured can be highly valuable.

### 15.2. Improvement Kata: Practicing Moving from Current State to Target Condition

A common interpretation of **Toyota Kata / Improvement Kata**:

1. Understand the **direction/challenge** around value.
2. Grasp the **current condition** through observation.
3. Establish the next achievable **target condition**.
4. Take **experimental steps** to overcome unknown obstacles.
5. Compare predictions with what actually happened and keep learning.

Example:

| Kata Element | Course Enrollment Team |
| --- | --- |
| **Direction** | Learners self-enroll reliably without needing support. |
| **Current condition** | Many tickets about timeouts and unclear status. |
| **Next target condition** | Users can verify status after network errors within the trial scope. |
| **Obstacles** | API lacks safe status lookup; retry tests are missing. |
| **Next experiment step** | Build lookup slice with authz/idempotency tests and gather feedback. |
| **What was learned** | Compare completion rate, tickets, and guardrails against predictions. |

A **target condition** is nearer and more concrete than a long-term vision. After reaching it or learning something new, the team chooses the next target rather than writing an immutable plan for every detail.

### 15.3. Coaching Kata: Questions That Help Teams Solve Problems Themselves

A facilitator/leader can ask:

- What is the target condition we are working toward?
- What is the actual current condition we see?
- Which obstacle is being addressed first?
- What is the next small experiment step?
- What do we predict will happen?
- When can we review the actual results?
- Where did what happened differ from our prediction?

Coaching does not mean leaders abdicate responsibility. Those with authority must still **remove cross-team impediments, grant legitimate access, uphold quality standards, and support capacity**.

### 15.4. A3: One Sheet for Structured Thinking

**A3 problem solving** can be summarized as:

| Section | Content |
| --- | --- |
| Context and value | Why is this problem worth solving? |
| Current condition | Data, observations, and constraints. |
| Gap | How does current performance differ from the target condition? |
| Possible causes | Hypotheses and evidence to verify. |
| Countermeasure/experiment | Smallest testable change. |
| Plan | Scope, owner, milestones, metrics, guardrails. |
| Follow-up | Results and next decisions. |

**An A3 is not a long form requiring signatures for every change.** Its value lies in **transparent reasoning, shared learning, and verifying decisions**.

## 16. Scrum: Turning Sprint Review and Retrospective into Learning Loops

### 16.1. Two Kinds of Questions in Two Different Events

In Scrum, inspection and adaptation happen continuously, yet **Sprint Review** and **Sprint Retrospective** emphasize different perspectives:

| Event | Focus | Useful Signals | Next Action |
| --- | --- | --- | --- |
| **Sprint Review** | Inspect Sprint outcome, progress toward Product Goal, and product context; collaborate on what to do next. | Increments meeting DoD, user feedback, market shifts, usage data. | Product Backlog may be adjusted to maximize value. |
| **Sprint Retrospective** | Plan ways to increase quality and effectiveness of the Scrum Team. | Workflow, defects, DoD, collaboration, incidents, tools, relationships, processes. | Select testable way-of-working improvements. |

These are not isolated rooms. Feedback in Sprint Review can reveal a need to improve testing; an impediment in Retro can prompt the Product Owner to invest in observability. Every decision still needs **accountability and evidence**.

### 16.2. How Does a Sprint Retrospective Produce an Experiment?

Example:

- **Observation:** three PBIs missed DoD because integration testing piled up at Sprint end.
- **Problem:** inability to produce an early integrated Increment.
- **Hypothesis:** splitting PBIs into vertical slices and defining tests during refinement reduces late integration bugs.
- **Experiment:** in the next Sprint, apply to two suitable PBIs, with testers and Developers clarifying together.
- **Metrics:** time until first working integration build, PBI work item age, stage where defects are caught.
- **Guardrails:** do not weaken DoD, do not skip security/consistency tests.
- **Check:** inspect data and feedback at the next Retro, rather than only asking "how did everyone feel?".

Not every improvement must wait for the next Sprint to start. If the main pipeline is red, the team must respond according to risk immediately rather than waiting for Retrospective. Some improvements can happen **mid-Sprint** provided they do not compromise goals or quality criteria.

### 16.3. Daily Scrum Is an Opportunity to Adjust Near the Goal

The Daily Scrum is an event for Developers to **inspect progress toward the Sprint Goal and adapt the Sprint Backlog**, not a status-report meeting for management. During it, Developers may notice:

- Which item is blocked.
- A technical assumption that just proved wrong.
- A need to coordinate early with domain experts.
- A need to focus on finishing the Increment before pulling new work.

Learning and small adjustments can begin right away. You do not need a formal measurement program for every daily decision, yet **recurring problems deserve to be captured as structured experiments**.

### 16.4. Product Owner, Developers, and Scrum Master Support the Loop

- **Product Owner:** states value goals, clarifies outcomes, manages Product Backlog order, and decides product trade-offs within authority.
- **Developers:** build Increments meeting DoD, execute technical improvements, and collaboratively adapt the Sprint Backlog toward the Sprint Goal.
- **Scrum Master:** serves the Scrum Team and organization in effective Scrum adoption, helps remove impediments, and coaches inspect-and-adapt practices.

A Scrum Team **self-manages** how ideas become value. Improvement experiments must not be used to insert a "Retrospective approver" or turn the Scrum Master into someone assigning tasks to Developers.

### 16.5. Improvement Must Not Arbitrarily Alter DoD

Suppose a team tries to boost throughput by changing "Done" from **integrated, verified software** to **code merged**. The number may rise without proving better effectiveness; it merely **changed the measurement definition** and lowered standards if prior checks were mandatory.

Better approach:

1. Keep the Done boundary transparent and compliant with organizational standards.
2. Find why testing/verification is slow.
3. Optimize the process while preserving equivalent verification.
4. If a valid DoD policy change occurs, announce it and avoid comparing old and new metrics as the same baseline.

## 17. Kanban: Evolutionary Improvement Based on Workflow

### 17.1. Visualizing Workflow and Bottlenecks

Kanban makes visible **which items are started, waiting, and finished**. An illustrative workflow:

~~~mermaid
flowchart LR
    A["Ready"] --> B["Developing"]
    B --> C["Review / CI"]
    C --> D["Verify"]
    D --> E["Done"]
    C -. "Rework" .-> B
    D -. "Rework" .-> B
~~~

What matters is not using these exact column names, but having a **Definition of Workflow (DoW)**: item types, start/finish boundaries, states, WIP control, and explicit transition policies.

If a card is blocked, it must stay visible. Removing it from the board or temporarily "closing" it to make WIP look good blinds the team to queue causes.

### 17.2. Watching Items That Age Beyond Expectation

Example:

- The team's historical SLE for a PBI type is "most similar items complete within a given timeframe."
- An in-progress PBI has unusually high **work item age**.
- The team inspects which step is waiting, which conditions are unmet, and who can help.

**SLE (Service Level Expectation)** is a probabilistic expectation of completion time under a defined workflow and appropriate data, **not an automatic contractual SLA**. Never use SLE as a hard deadline forcing members to skip tests or mark Done early.

### 17.3. Pairing WIP Limits with Hypotheses

A common mistake is setting a WIP limit without explaining **why** or what to do when it is hit. To test lowering WIP to reduce cycle time, the team needs to:

1. Identify which queue affects which part of the workflow.
2. Agree on behavior when WIP is full: help finish, unblock, fix tests, review.
3. Publish urgent-exception handling and WIP counting rules.
4. Capture baseline and record the policy change.
5. Observe work item age, cycle time, throughput, defects, and workload.
6. Decide whether to keep or adjust the WIP limit based on results.

**Lowering WIP is only a countermeasure**, not a product goal. If the real bottleneck is an unavailable external service, intervene on the dependency instead of merely squeezing card counts on the board.

### 17.4. Daily Adjustments vs. Formal Experiments

| Situation | Sensible Action |
| --- | --- |
| One item blocked due to missing log-read permissions | Request authorized access or help from an authorized person immediately; log blocker if needed. |
| Many items blocked at the same review step | Form a hypothesis and trial a new review policy with metrics. |
| Data shows rising WIP and lengthening cycle time | Inspect workflow, trial WIP limits/smaller batches, and observe. |
| User feedback reveals wrong business behavior | Triage defect/incident, handle by risk, involve PO as needed. |
| Policy change verified effective | Update explicit policies and continue monitoring. |

Continuous improvement does not require turning **every small decision into an A/B experiment**. Scale the formality of an experiment to the level of risk and difficulty of assessing effects.

## 18. XP and Engineering Practices: Shrinking Feedback Delays to Learn Faster

### 18.1. Test-Driven Development as a Code-Level Feedback Loop

In **Test-Driven Development (TDD)**, the **Red → Green → Refactor** cycle creates a continuous engineering experiment:

1. Write a test expressing needed behavior and confirm it fails for the expected reason.
2. Write minimal code to satisfy the behavior.
3. Improve design while tests protect behavior.

This is not the sole proof of system quality. Green unit tests do not prove concurrent transactions or authorization behave properly under integration. Those risks require **integration tests, contract tests, and other checks**.

### 18.2. CI and Short-Lived Branches Shrink the Gap Between Decision and Feedback

If a team keeps separate branches for weeks, they may not discover conflicts until merge. **Continuous Integration** and small changes bring integration feedback forward:

| Observed Problem | Technical Hypothesis | Experiment |
| --- | --- | --- |
| Contract bugs only appear late in Sprint | API/consumer integrated late. | Small PRs, contract tests, and frequent integration. |
| Reviews wait long and PRs are hard to read | Changes too large, understood by few. | Narrow PR slices, risk notes, pairing where appropriate. |
| Mainline stays red for long periods | No reaction policy when checks fail. | Agree to prioritize safe fix/revert, record and measure recovery time. |
| Unreliable CI tests | Shared data, timing dependencies, or unstable environments. | Isolate data, fix synchronization, clarify reproducibility. |

**Technical optimization experiments also need guardrails.** Never shorten pipeline time by disabling mandatory tests or bypassing access checks.

### 18.3. Pairing, Refactoring, and Knowledge Sharing

A pairing experiment for complex changes might aim to:

- Reduce review rounds caused by missing context.
- Catch edge conditions early.
- Share knowledge of dependent components.
- Reduce risk when only one person knows how to handle incidents.

To verify, look at rework counts, waiting times, post-merge defects, and participant feedback. Do not judge pairing by **lines of code produced per person**, nor force pairing on every change when cost outweighs benefit.

### 18.4. Technical Experiments vs. Lowering Quality Standards

A good technical improvement can:

- Cut waiting time via parallel test runs **while keeping verification scope intact**.
- Reduce integration bugs via contract tests.
- Lower change cost via test-protected refactoring.
- Reduce incidents via data controls backed by concurrency tests.

Conversely, deferring hard bugs to "do later" for temporary speed **accumulates debt and risk**. What matters is **the ability to deliver value reliably**, not typing speed.

## 19. Organization and People: Enabling a Learning Culture

### 19.1. Improvement Loops Require Permission to Tell the Truth

If a tester is blamed for reporting a bug on the last day of a Sprint, next time they may stay silent. If the person watching CI is punished for a red pipeline, they may disable checks. **Data becomes distorted** and the team loses sight of real issues.

**Psychological safety** is the condition where people can raise doubts, ask for help, challenge ideas, and admit mistakes without fear of humiliation or retaliation. It **does not eliminate accountability**: everyone must still uphold DoD, data rules, and professional standards; dangerous behavior must be addressed through policy.

### 19.2. Leaders Help Teams Learn Rather Than Supplying All Answers

An improvement facilitator can ask:

- What do we see in data or direct observation?
- How are users or the team affected?
- Which explanations are still assumptions?
- If we try a small change, what do we predict will happen?
- Which safety limits must not be crossed?
- Do executors have sufficient authority, time, tools, and expertise?
- When and who will check the outcome?

Servant leadership here means **removing impediments, building capability, and protecting goals**, not "assigning responsibility and walking away."

### 19.3. Cross-Functional Learning

An improvement in course enrollment may involve:

- **Product Owner:** clarifies needs, goals, and priorities.
- **Developers:** design/implement and verify the Increment.
- **Testers:** explore scenarios and bring risk-based tests forward.
- **Support:** shares common user situations.
- **Operations:** provides data/observability and rollout risk insight.
- **Security/privacy:** preserves mandatory boundaries.

An improvement loop fails if it optimizes developers' work merely by **pushing waiting, rework, or manual support onto another department**. Look across the full chain from need to real usage outcomes.

### 19.4. Publishing Hypotheses and Decisions Keeps Knowledge Alive

An **experiment log** can live wherever the team already tracks work, linking to:

- Problem and baseline data.
- Trial decision and executors.
- Changes actually applied.
- Results, limitations, and side effects.
- Decision to keep/change/revert.
- Policies/tests/PBIs updated after learning.

Do not build a heavy new reporting system. Ensure **new joiners can still understand why a policy exists**, rather than only hearing "that's how we've always done it."

## 20. Anti-Patterns That Break Improvement Loops

| Anti-Pattern | Why Dangerous? | Fix |
| --- | --- | --- |
| **Retro only records feelings, no experiments** | Unknown whether actions work. | Pick one small hypothesis, owner, metric, and check date. |
| **Starting with a favorite tool/solution** | May solve the wrong problem. | Describe observation, gap, and mechanism before choosing countermeasures. |
| **Blaming "people lack proactivity"** | Hides system causes, makes people afraid to report truth. | Use data, observation, and testable hypotheses. |
| **No baseline** | No idea what improved relative to what. | Record current state, scope, timeframe, and measurement rules. |
| **Changing many things at once and claiming one cause** | Impossible to tell which factor worked. | Narrow trial, record all concurrent changes and confounders. |
| **Switching metrics after seeing results to "succeed"** | Misleading reports, loss of trust. | Publish metrics before testing; log reasons if changed. |
| **One metric represents all success** | Easy to gain speed by cutting quality. | Combine primary metric with balancing guardrails. |
| **Ranking individuals by story points/commits/bugs** | Incentivizes gaming metrics and hiding defects. | Use metrics to improve the system. |
| **Ignoring unfinished items** | Looking only at Finished items misses aging queues. | Track work item age, blocked items, and WIP alongside cycle time. |
| **Inferring causation from before–after alone** | Vulnerable to seasonality, work mix, other changes. | Note limitations; use appropriate controls when needed. |
| **Testing on users before safety checks pass** | Can corrupt data, leak info, or cause harm. | Respect DoD, policies, risk reviews, and decision authority. |
| **Using feature flags instead of authorization** | Users can call hidden APIs directly. | Enforce server-side authn/authz; flags only manage rollout. |
| **Declaring Done by moving board status** | Does not reflect real Increment; skews metrics. | Keep completion criteria and measurement points transparent. |
| **Small trial without a rollback mechanism** | Side effects linger when wrong. | Assess reversibility, data impact, and side effects. |
| **Never asking users** | Speeds up building things with no value. | Observe real outcomes and feedback. |
| **Never asking practitioners** | Misses causes invisible to dashboards. | Gemba and respectful multi-perspective dialogue. |
| **Too many improvement initiatives at once** | Inflates WIP, muddies results, causes overload. | Cap active experiments, prioritize high-impact problems. |
| **Experiment finishes but nobody decides** | Data leads to no change. | Set review date, owner, and action branches upfront. |
| **One failed trial bars future proposals** | Team fears learning from wrong hypotheses. | Distinguish safe learning trials from irresponsible execution. |
| **Standardizing without revisiting** | A policy good in old context can bottleneck a new one. | Watch guardrails and re-evaluate when conditions shift. |

## 21. Organizing a Right-Sized "Experiment Backlog"

### 21.1. Why Prioritize Improvement Work Too?

With 20 ideas after a Retro, the team should not launch all 20. Each experiment consumes **capacity, focus, and measurement effort**, potentially threatening the Sprint Goal or operational commitments if unmanaged.

A small improvement list might include:

| ID | Problem | Hypothesis | Impact If True | Cost / Trial Risk | Status |
| --- | --- | --- | --- | --- | --- |
| IMP-01 | Verify waits long | Early integration shrinks queue | Fewer late defects | Low (slice 2 PBIs) | Trialing |
| IMP-02 | CI frequently misreports | Isolating test data cuts flakiness | More reliable feedback | Medium | Waiting |
| IMP-03 | Learners ask status | True status lookup reduces tickets | Better self-service | Medium–high due to data | Needs safe design |
| IMP-04 | Retro has no follow-through | Recording owner and review date raises verified work | Sustainable improvement | Low | Ready |

These statuses are **illustrative examples**, not Scrum or Kanban rules. Teams can keep product-related improvement ideas in the Product Backlog or in a separate improvement list if suitable, **without splitting lists in a way that hides overall capacity**.

### 21.2. How to Pick the Next Experiment?

Consider:

1. **Impact:** how does the problem affect users, quality, or workflow?
2. **Learning value:** will the experiment distinguish key hypotheses?
3. **Cost and risk:** can it be tested safely, reversed, and measured?
4. **Dependencies:** which people, environments, or data are needed beforehand?
5. **Capacity:** can someone actually execute and review it?
6. **Urgency:** is there an active incident or mandatory control needing immediate action?

A **cheap idea that solves an unimportant problem** is not always worth prioritizing. A serious safety issue should not sit at the bottom just because "testing takes effort."

### 21.3. Minimal Experiment Board

~~~mermaid
flowchart LR
    A["Improvement idea"] --> B["Clarify problem, baseline, guardrails"]
    B --> C["Ready to test"]
    C --> D["Testing"]
    D --> E["Evaluate results"]
    E --> F["Keep / standardize"]
    E --> G["Adjust / test next"]
    E --> H["Revert / close"]
    G --> B
~~~

This is an **experimental learning flow**, never an approval gate slowing down every change. Teams should cap active experiments and verify whether they create value.

### 21.4. Copyable "One-Card Experiment" Template

~~~markdown
## IMP-XX — [Improvement Name]

**Actual problem:** ...
**Affected parties:** ...
**Current state / baseline:** ... (measurement window, source, and counting rule)
**Target condition:** ...

**Hypothesis:** If ... then ... because ...
**What would refute the hypothesis:** ...

**Smallest experiment:** ...
**Scope and duration:** ...
**Owner / collaborators:** ...
**Primary metric:** ...
**Supporting signals:** ...
**Guardrails / stop conditions:** ...
**Reversibility and data risks:** ...

**Observed results:** ...
**Limitations / confounders:** ...
**Compared to prediction:** ...
**Decision:** Keep / Adjust / Revert / Try another
**Lessons and next steps:** ...
**Review date:** ...
~~~

If the experiment is a minor working-agreement tweak within one team, the record can be shorter. For trials impacting real users, finances, or data, apply commensurate **expert review and authorization**, without substituting a one-page template for required obligations.

## 22. Practice Exercises and Suggested Solutions

### Exercise 1 — Separating Observation, Hypothesis, and Solution

A team says:

1. "This week 7 PRs waited for review longer than one day."
2. "Developers lack initiative so reviews are slow."
3. "We must buy a new review-management tool."
4. "Maybe the sole reviewer is the bottleneck."
5. "If we have a backup reviewer, wait time will drop."

**Task:** classify each statement as fact, interpretation/hypothesis, or solution. List missing information needed to test the main hypothesis.

**Suggested solution:**

- **(1)** is a verifiable observation, though we still need total PR count, timeframe, and the definition of "waiting."
- **(2)** is an unsupported blame judgment, not a good problem description.
- **(3)** is a proposed solution, unclear on how it reduces waiting.
- **(4)** is a bottleneck hypothesis.
- **(5)** is a testable prediction/countermeasure, needing scope, metrics, and guardrails.

You can check wait time by reviewer, PR type, on-call/leave schedules, and availability of qualified backups. If most time comes from slow pipelines rather than waiting on reviewers, the hypothesis needs revision.

### Exercise 2 — Writing a Falsifiable Hypothesis

Problem: the team has many unfinished PBIs at Sprint end. Over three Sprints, most items were blocked at integration testing. Someone proposes "let's apply pair programming to all work."

**Task:** write a hypothesis following **If… then… because…**, with a baseline, one primary metric, two guardrails, and a situation that would refute the hypothesis.

**Example answer:**

> If PBIs with frontend–API–DB dependencies are clarified with examples and developed as vertical slices from the start of the Sprint, then integration-testing wait time will drop compared to comparable PBIs, because contract conflicts and integration defects surface earlier.

- **Baseline:** Verify wait time and time to first integrated build over the previous three Sprints.
- **Primary metric:** work item age in Verify or total Verify wait time measured consistently.
- **Guardrails:** do not drop DoD; do not increase post-release defects; also watch tester load.
- **Refute/adjust:** if early integration happens yet wait time stays flat and data shows environment contention, test the environment hypothesis instead of expanding pairing further.

Do not mandate pairing for every item merely because it was the first idea mentioned.

### Exercise 3 — Picking the Smallest Experiment

A team has a problem: **only one specialist knows how to verify data migrations**. When that specialist is away, all DB changes stall. Three proposals exist:

- A. Completely redesign the database architecture.
- B. Have another engineer pair with the specialist, write a migration verification checklist, and trial it on a low-risk change.
- C. Skip migration reviews so nobody has to wait.

**Task:** choose the initial experiment, explain reversibility, and name two verification metrics.

**Hint:** **B** is usually a small experiment that spreads knowledge without dropping controls. Measure wait time for qualified reviewers and count migration rework or errors in test environments. A carries high cost/risk before proving the cause; C lowers quality standards and can cause harm.

### Exercise 4 — Reading Before–After Results

Hypothetical data:

| Period | Completed PBIs | Median Cycle Time | Post-Release Defects |
| --- | ---: | ---: | ---: |
| Before trial | 12 | 8 days | 1 |
| After WIP-limit trial | 13 | 5 days | 3 |

**Questions:**

1. Which metric appears to improve?
2. Why can't the trial yet be called a success?
3. What additional data should be collected?
4. What must the team do if all three post-release defects are severe?

**Hint:** median cycle time dropped, and period throughput rose slightly if period lengths match; however, rising defects represent a guardrail requiring investigation. Inspect severity, user volume, item types, DoD, and testing practices. If defects are severe, prioritize incident response, protect users, and inspect impact before expanding the policy; never trade quality for cycle time.

### Exercise 5 — Calculating Rates and Stating Interpretation Limits

The team trials a post-timeout status lookup page:

- Before: **80 status tickets** across **2,000** learners attempting enrollment.
- After: **60 status tickets** across **2,100** comparable learners.

**Tasks:**

1. Compute the rate for both periods.
2. Compute the approximate percentage-point difference.
3. Explain why the change cannot yet be declared the sole cause.
4. Name two product guardrails.

**Suggested solution:**

\[
\text{Before}=\frac{80}{2.000}\times100\%=4\%.
\]

\[
\text{After}=\frac{60}{2.100}\times100\%\approx2{,}86\%.
\]

\[
\text{Difference}\approx4\%-2{,}86\%=1{,}14\text{ percentage points}.
\]

Consider differences in users, load, course types, ticket-logging rules, and concurrent changes. Guardrails include **no duplicate enrollments** and **no unauthorized access to another learner's data**; latency and practical usability can also be tracked.

### Exercise 6 — Designing the Decision After a Failed Trial

A team adds a 30-minute daily meeting to reduce waiting between frontend and backend. After two weeks:

- API contract waiting time did not improve.
- Meeting hours increased.
- Practitioners report less focus time.
- Contract tests still do not exist.

**Task:** write a conclusion covering **observation, hypothesis, limitations, guardrails, decision, and next action**.

**Hint:** the hypothesis "more sync meetings reduce waiting" was unsupported by data; side effects on time load appeared. The team can stop the trial meeting, clarify why API contracts change/wait, and test contract tests with a notification policy. Never label members "uncooperative" simply because the first intervention did not work.

### Exercise 7 — Checking Whether a WIP Change Actually Improves End-to-End Flow

A team lowers WIP from 8 to 4. Fewer cards sit in Developing, yet many cards in Review still wait over 10 days. The dashboard only reports **cycle time of Done items**, hiding in-progress items.

**Task:** propose three additional metrics/evidence sources and two follow-up trial changes.

**Hint:**

- Check **work item age** of unfinished Review items.
- Record blocked causes, reviewer rights, and per-step wait times.
- Inspect throughput, rework quality, and cycle time distribution—not just the median.
- Trial qualified backup reviewers or move API/test verification earlier.
- Only adjust WIP again after understanding the bottleneck, without forcing cards to Done early.

### Exercise 8 — Distinguishing Safe vs. Impermissible Experiments

A team wants to raise paid-course enrollment completion. They propose:

1. Testing two confirmation message wordings after both are verified accurate and approved.
2. Turning off authorization and idempotency checks in group A to see if completion rises.
3. Testing a payment-page prototype with mock data and consenting participants.
4. Pushing a new schema to production without compatibility checks to see where it breaks.

**Question:** which options may be appropriate experiments and why? Which security, privacy, and quality obligations cannot be skipped?

**Hint:** (1) may be considered per policy, with measurement and data boundaries; (3) may suit UX research under consent and safe data. (2) and (4) are inappropriate because they intentionally disable critical safeguards and can cause harm. A/B testing never alters authorization obligations or transactional correctness.

### Exercise 9 — Designing a PDCA Cycle for CI

Information:

- Mandatory CI usually takes **35 minutes** from push to result.
- Some jobs wait long for runners; some integration tests are flaky.
- The team considers speeding up by removing integration tests.

**Task:** fill in **Plan, Do, Check, Act** to learn what causes the delay and cut feedback time without losing reliability.

**Hint:**

- **Plan:** measure runner queue, setup, unit/integration runtime; hypothesize parallel runs and test-data isolation reduce time.
- **Do:** trial test tiering, parallelizing independent suites, and isolating data within allowed scope.
- **Check:** compare feedback time, flaky rate, mainline health, risk-based test coverage, post-merge defects; confirm all mandatory checks still run.
- **Act:** keep helpful changes, fix unstable parts or revert if quality drops; plan next test if runner capacity is the real bottleneck.

### Exercise 10 — Does Retrospective Actually Lead to Improvement?

A Scrum team writes "need better communication" every Retro. After four Sprints, nothing concrete changed. Meanwhile, Sprint Review keeps hearing that enrollment status is confusing.

**Task:** propose one experiment for **way of working** and one for **the product**, specifying owners and distinct verification criteria.

**Hint:**

- **Way of working:** before building PBIs with asynchronous states, hold a short clarification session among PO, Developers, QA, and support; add retry/timeout examples. Watch post-code clarification frequency, late defects, and DoD quality.
- **Product:** trial a self-service status lookup flow on a verified integrated build for an eligible user group. Watch self-service completion, message comprehension, and data/authz guardrails.

The Product Owner orders the Product Backlog; Developers create Increments meeting DoD; the Scrum Master supports Scrum Team effectiveness. The two trials may relate, yet **metrics from one must not be treated as direct proof for the other**.

### Exercise 11 — Reporting Results While Accounting for Confounders

A team trials lowering WIP for two Sprints:

- The baseline Sprint had one member off for a week and a test-system outage.
- The trial Sprint had full staffing and no environment outages.
- Cycle time dropped sharply.

**Task:** write **two accurate reporting statements** and **one statement you should not write**.

**Accurate example:**

> "In the trial Sprint, observed cycle time dropped compared to the baseline Sprint under the same measurement points. However, capacity and test-environment conditions differed, so there is insufficient evidence to conclude lower WIP was the sole cause."

**Statement not to write:**

> "Lowering WIP proved the team is 40% faster in every Sprint."

The team can continue observing multiple periods under comparable conditions and inspect queues/bottlenecks directly.

### Exercise 12 — Writing a Complete Experiment Card

Pick a real issue or learning scenario: long PR reviews, ambiguous backlog items, learners unaware of enrollment status, flaky CI, or late integration defects.

Complete all items:

1. **Observed evidence** with subject, scope, and timeframe.
2. **Improvement gap** and desired value.
3. **Two testable cause hypotheses.**
4. **One prioritized small experiment**, explaining why rather than testing both at once.
5. **Baseline, primary metric, and two guardrails.**
6. **Review timing**, decision authority, and early-stop cases.
7. **Three hypothetical outcomes:** improved, unchanged, insufficient evidence; plus corresponding decisions.

**Assessment rubric:**

| Criterion | Meets Standard When |
| --- | --- |
| **Clear problem** | Does not confuse a desired activity with a needed outcome. |
| **Falsifiable hypothesis** | Has mechanism, prediction, and evidence that could refute it. |
| **Small, safe experiment** | Bounded and keeps mandatory controls intact. |
| **Consistent measurement** | Defines boundaries, sample, and comparison rules. |
| **Sensible guardrails** | Does not trade speed for severe defects, privacy loss, or overload. |
| **Reasoned decision** | Does not infer absolute causation from a small sample. |
| **Next action** | Has an owner and post-trial learning verification criteria. |

## 23. Checklist for Running a Verifiable Improvement Loop

### Before Choosing a Solution

- [ ] Named which **users or workflow** are affected.
- [ ] Described the symptom using at least one source of real evidence.
- [ ] Separated facts, interpretations, assumptions, and proposed solutions.
- [ ] Consulted practitioners or value recipients in an appropriate context.
- [ ] Recorded baseline data, scope, and measurement points where possible.
- [ ] Defined a value-linked target condition instead of an arbitrary activity.
- [ ] Identified risks to control upfront rather than waiting until after the trial.

### When Forming a Hypothesis

- [ ] Hypothesis follows **if… then… because…** and can be wrong.
- [ ] Able to state what evidence would refute or weaken the hypothesis.
- [ ] Includes at least one way to test the cause, not just measure solution output.
- [ ] Considered alternative causes, dependencies, and unknowns.
- [ ] Did not conclude individual lack of effort without evidence.
- [ ] Selected solution scope is **small enough to learn and fits reversibility**.

### Before Testing

- [ ] Has an owner, collaborators, and decision authority for risky changes.
- [ ] Has start date, trial scope, and check timing.
- [ ] Selected primary metric matching the problem with documented counting rules.
- [ ] Set guardrails on DoD, defects, data, security, workload, and other obligations as needed.
- [ ] Defined early-stop conditions and mitigation actions if needed.
- [ ] For real users, mandatory controls and release criteria are met.
- [ ] Does not use experimentation to bypass expert review or legal requirements.

### During the Trial

- [ ] Executed within scope or clearly logged all deviations.
- [ ] Collected evidence matching predictions and side effects.
- [ ] Did not switch metrics just to make results look better.
- [ ] Monitored unfinished items, defects, user feedback, and dependencies as relevant.
- [ ] If a serious guardrail was violated, acted immediately per policy.
- [ ] Did not use metrics to blame or pressure individuals to compromise standards.

### When Evaluating and Continuing

- [ ] Compared observations against the **initial prediction**.
- [ ] Recorded sample size, timeframe, and confounders.
- [ ] Distinguished "signal of improvement" from "proven causation."
- [ ] Made a clear decision: **keep, adjust, revert, or collect more evidence**.
- [ ] Responsible person updated working agreements, DoW, tests, DoD, runbooks, or backlog as appropriate.
- [ ] Did not equate rising output/throughput with rising outcome or quality.
- [ ] Set conditions to re-observe when scale, work type, or risk changes.
- [ ] Captured lessons clearly enough for newcomers to understand **why the team chose the current way of working**.

This checklist supports **a learning conversation**. You do not need to turn every tiny change into a lengthy documentation workflow, yet **material risks must receive commensurate verification**.

## 24. Summary

**Creating an improvement loop from observation, hypothesis, to experiment** keeps Agile teams from getting stuck between two extremes: **acting on gut feeling** and **measuring endlessly without deciding**.

Practice sequence:

1. **Observe:** inspect actual work, users, and data; record facts before interpreting.
2. **Clarify the problem:** describe the gap between current state and a valuable goal.
3. **Hypothesize:** state a falsifiable mechanism, prediction, and test evidence.
4. **Test small and safely:** bound scope, secure authority/resources, baseline, metrics, and guardrails.
5. **Check results:** compare predictions with reality, recognizing confounders and uncertainty.
6. **Decide and learn:** keep, adjust, revert, or test next; assign an owner and follow-up.
7. **Repeat:** standardize what helps while staying ready to adapt as context shifts.

**Scrum** provides inspect-and-adapt opportunities through Sprint Review, Retrospective, and daily work. **Kanban** makes flow visible, controls WIP, and improves policies with data. **XP** creates short technical feedback loops through tests, CI, and small changes. **Lean/Kaizen** brings the team closer to real work, respects people, and tests evidence-based countermeasures.

What these approaches share is not **having lots of initiatives**, but **learning quickly about what matters, delivering value reliably, and improving the system of work without trading away safety or accountability to users**.

### Key Terms

| Term | Meaning |
| --- | --- |
| **Continuous improvement / Kaizen** | Continuously improving ways of working and outcomes through observation, experimentation, and learning. |
| **PDCA** | Plan–Do–Check–Act: plan, execute, check results, adjust/standardize. |
| **PDSA** | Plan–Do–Study–Act: emphasizes studying and learning from results rather than merely checking pass/fail. |
| **Build–Measure–Learn** | Loop to create a verification mechanism, measure, and learn about product assumptions. |
| **Gemba** | The real place where work and value happen; observing to understand the system. |
| **Baseline** | Current state used as reference, with defined scope, timeframe, and measurement rules. |
| **Problem statement** | Description of an improvement gap without imposing a solution. |
| **Target condition** | Near-term target state guiding the next experimental steps. |
| **Hypothesis** | A proposed mechanism with a prediction that can be refuted by evidence. |
| **Experiment** | Trying a bounded change with measurement and safety conditions to test a hypothesis. |
| **Falsifiability** | Ability to specify evidence that could show a hypothesis is wrong. |
| **Guardrail metric** | Metric or condition protecting quality, safety, or unintended effects while improving a primary metric. |
| **Confounder** | Another factor that can distort interpretation of before–after or cross-group results. |
| **Leading / lagging indicators** | Early signals of a mechanism / outcome signals appearing after some time. |
| **Outcome / output / activity** | Real user impact / artifact produced / action performed. |
| **A3 problem solving** | Concise summary of context, problem, causes, countermeasures, and results for discussion. |
| **Improvement Kata** | Improvement habit moving from direction, current condition, target condition to experiments and learning. |
| **Five Whys** | Technique probing causes via "why" questions, requiring link verification. |
| **WIP** | Work in Progress: number of items started but not Finished per workflow. |
| **Cycle time** | Elapsed time from Started to Finished for completed items under defined boundaries. |
| **Work item age** | Elapsed time an in-progress item has spent since Started. |
| **Throughput** | Number of items Finished in a given time period. |
| **Little's Law** | Relationship among WIP, throughput, and average time in system when assumptions hold. |
| **Definition of Workflow (DoW)** | How a Kanban team defines and operates flow, including boundaries, policies, and WIP control. |
| **Service Level Expectation (SLE)** | Probabilistic expectation of completion time under a workflow and appropriate data. |
| **Definition of Done (DoD)** | Official quality commitment for an Increment in Scrum. |
| **TDD / CI** | Test-Driven Development / Continuous Integration for fast technical feedback. |
| **Psychological safety** | Environment where people can raise issues, ask questions, and challenge ideas without fear of humiliation or retaliation. |
| **Experiment log** | Record of problem, hypothesis, change, results, limitations, and post-trial decision. |
