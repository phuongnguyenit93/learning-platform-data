# Reordering Priorities When New Evidence Emerges

## Learning objectives

After this lesson, you will be able to:

- Explain why **Product Backlog order is a revisable decision**, especially when the team gains new feedback, data, or insights.
- Distinguish **evidence**, **assumptions**, **opinions**, **noise signals**, and **mandatory constraints** before changing priorities.
- Apply a workflow to intake, verify, assess impact, reorder, and communicate decisions while keeping **opportunity costs** transparent.
- Practice reordering a backlog based on product goals, user value, urgency, risk, evidence confidence, and available capacity.
- Explain how to handle new information in **Scrum**, **Kanban**, and when work is already in progress.
- Design verification after changes: does the new order produce desired user outcomes, or merely keep the team busy?

## 1. Why might priority order have to change?

A **Product Backlog** is not a once-and-done to-do list. In Scrum, it is an **emergent, ordered list** of what is needed to improve the product. That order reflects current decisions based on what the team knows today, the product goal, and active constraints.

In software projects with high uncertainty, teams rarely know everything about users, markets, system behavior, and technical options during initial planning. Every pilot, release, interview, incident, or regulatory update brings new knowledge.

**Example:** an online learning platform plans to prioritize custom PDF certificates. After observing learners, the team finds many drop out because they cannot easily locate the lesson they left off. If the current goal is **increasing course completion**, prioritizing a **“Resume Learning”** capability may create impact sooner than certificates. The team should inspect evidence quality before changing order.

Agile thinking shows in two core ideas:

- **Responding to change over following a plan:** plans adjust when reliable information points to a better option.
- **Welcoming changing requirements for the customer's competitive advantage:** learning something new can reshape product content, sequence, or implementation.

Still, **changing priorities does not mean changing goals and restarting everything daily**. The product goal and existing commitments anchor how evidence is evaluated, while the backlog is where the team adjusts its path toward the goal.

### Outputs and outcomes must be separated

| Evaluation Level | Question | Example |
| --- | --- | --- |
| **Activity** | What did we do? | Held three interviews and ran one Sprint. |
| **Output** | What capability did the product gain? | Deployed the “Resume Learning” button. |
| **Outcome** | Did user behavior or value change? | Learners return to unfinished lessons faster and resume more often. |
| **Long-term impact** | Did business and user goals improve sustainably? | Course completion rises without introducing progress-data bugs. |

Finishing a feature does not prove the priority order was right. **New evidence should lead to a verifiable decision**, not just another shipped feature.

## 2. What counts as new evidence?

**Evidence** is information with a clear source and context that strengthens or refutes an assumption behind a product decision. Evidence can be quantitative or qualitative; its quality depends on collection method, representativeness, consistency, and relevance to the question at hand.

| Information Source | Concrete Example | Value and Limitations |
| --- | --- | --- |
| **Product usage data** | Within a defined learner cohort, return rate to unfinished lessons is low. | Shows what happens; does not automatically explain why. |
| **User observation** | Pilot learners fail to notice the link back to prior lessons. | Reveals friction and shapes hypotheses; small samples don't speak for everyone. |
| **Interviews and support** | Many learners describe trouble finding where they left off. | Adds context; watch out for listening only to the loudest voices. |
| **Comparative experiments** | A learning-flow change tested against an appropriate comparison group. | Raises confidence when well designed and measured; watch bias and side effects. |
| **Reproducible incidents and bugs** | Duplicate enrollments cause double billing. | May demand immediate fixes due to severe impact even if counts are still small. |
| **Mandatory requirements** | Data-protection rule taking effect on a fixed date. | Verify text, scope, and effective date; usually a constraint, not a mere wish. |
| **Technical findings** | Current design fails required data-safety guarantees. | Affects feasibility of other items; confirm via concrete analysis and testing. |
| **Market intelligence** | A competitor launches a new feature. | Suggests possibilities yet does not prove our own users need it. |

Opinions like “users will definitely love this” or “leadership wants it now” are **inputs to investigate**, not automatically evidence strong enough to flip backlog order.

### 2.1. Evaluating evidence reliability

Before deciding, the team should ask:

1. **What is the source?** Who collected it, when, and how? Can it be verified?
2. **Who does it involve?** New learners, paying learners, instructors, or all users? Does the sample match the target audience?
3. **What is the impact?** How many people, how severe, how frequent, and how does it hit the goal?
4. **Are there alternative explanations?** Is low return rate due to UI, hard content, exam season, or tracking errors?
5. **Is there corroborating evidence?** Do product logs, interviews, tests, and support tickets agree?
6. **What would change our minds again?** Define validation criteria upfront to avoid cherry-picking data that confirms priors.

Sometimes **one confirmed security incident** justifies top priority immediately due to severe fallout. For a low-risk UI suggestion, teams may run a small experiment before committing broadly. **The evidence bar should match the cost of being wrong**, rather than requiring identical data for every proposal.

### 2.2. Distinguishing signals from causal claims

Suppose course completion drops after a release while many learners complain about finding unfinished lessons. Both events may relate, yet alone they do not prove **missing a “Resume Learning” button is the sole cause**.

A sound approach:

- Check definitions of completion rate, user cohort, timeframe, and data quality.
- Observe or interview learners to pinpoint specific obstacles.
- Form a testable hypothesis: “Showing the most recent unfinished lesson immediately lowers time to resume.”
- Test a small change with clear metrics and safety conditions.
- Compare outcomes and check for side effects on load speed, access control, or progress saving.

**New evidence can justify reordering a small experiment**, even when it is too weak to justify committing to a huge feature. That is how Agile trims the risk of big bets under limited knowledge.

## 3. Signals that the backlog needs re-evaluation

Do not reshuffle the backlog on every stray piece of news. Still, these situations deserve evaluation:

| Signal | Priority Question |
| --- | --- |
| An item's value proves lower than assumed | Does it still contribute significantly to the Product Goal? |
| A newly discovered user problem | How many are affected; what small test clarifies it? |
| Critical defect, safety, or security issue | What is the damage; must incident procedures fire right away? |
| Time-bound legal or contractual duty | What is mandatory, what date is confirmed, who owns it? |
| A solution turns out much costlier than planned | Is there a smaller option or dependency order to adjust? |
| A confirmed technical risk | Does a foundational item need doing first to avoid blocking the whole journey? |
| An experiment disproves a product hypothesis | Should we keep investing, stop, adjust, or pivot? |
| Business conditions shift | Which goals or constraints actually changed and got confirmed? |

In adaptive projects, a backlog can change in **order**, **content**, **detail level**, **item count**, and **experiment scope**. Often the best decision is **removing an item**, rather than keeping it just because it was written early on.

## 4. Evidence-based prioritization update process

A lightweight yet transparent workflow helps teams avoid two extremes: clinging rigidly to plans or chasing the newest opinion.

```mermaid
flowchart TD
    A[New signal or evidence] --> B[Verify source and scope]
    B --> C[Clarify goal and problem]
    C --> D[Propose response options]
    D --> E[Assess value, risk, effort, dependencies]
    E --> F{Need to reorder?}
    F -->|No| G[Log reason, monitor, or gather more data]
    F -->|Yes| H[Accountable role updates order]
    H --> I[Update backlog & communicate trade-offs]
    I --> J[Experiment or deliver, verify results]
    J --> K[Update understanding and backlog]
    G --> K
    K --> B
```

### Step 1. Record facts and sources

Document observations before jumping to solutions.

**Too vague:** “Must build resume learning right now.”

**Clearer:** “In usability tests with active learners, multiple users lost time hunting for unfinished lessons; we need to measure impact on continuation.”

Notes should capture timestamp, user group, source, and someone who can elaborate. Avoid heavy bureaucracy for minor comments, yet trace major priority shifts back to evidence.

### Step 2. Verify and classify urgency

Distinguish:

- **Immediate incidents:** severe impact on safety, security, funds, data, or core service availability. May invoke incident response, followed by backlog updates for permanent fixes.
- **Deadline-bound constraints:** verified legal, contractual, or real dependencies. Factor due dates directly into evaluation.
- **Value opportunities:** user friction or hypotheses that could boost experience. Compare against competing opportunities.
- **Uncertain signals:** ideas worth a small test, further evidence gathering, or parking for later.

Never mark something “urgent” solely because of a senior title. Ask **what is genuinely lost if handled later**.

### Step 3. Restate the goal and hypothesis

Write clearly what the priority shift aims to improve.

Example:

> Goal: increase return and completion rates for Intro to Java. Hypothesis: surfacing the most recent unfinished lesson lowers search time and boosts study continuation.

If no connection to the product goal exists, an appealing idea may wait even if easy to build.

### Step 4. Consider options, including “do not build yet”

Not every feedback item requires building a full feature. Options include:

1. Fix an existing bug or guidance text.
2. Make a small UI tweak and validate.
3. Interview/observe further to confirm root cause.
4. Build a tightly scoped functional slice.
5. Reorder the backlog and build a larger piece.
6. Keep existing order, documenting why evidence is weak or value is lower.

If delaying decisions carries high risk, act early. If risk is low while understanding is weak, **buying information cheaply** beats broad commitments.

### Step 5. Evaluate with shared criteria

Compare both new candidates and current top items against the same questions:

| Criterion | Question |
| --- | --- |
| **Value and goal** | Which user or business outcome does the item change? |
| **Urgency** | How does delay forfeit gains or escalate losses? |
| **Confidence** | How direct is the evidence? What remains an assumption? |
| **Effort & complexity** | Can a smaller slice work? Where is estimation uncertainty? |
| **Quality risk** | Does it affect security, data, operations, usability, or compatibility? |
| **Dependencies** | What prerequisites or decisions come first? Does it unblock other work? |
| **Opportunity cost** | Pushing this up means what shifts down, pauses, or gets renegotiated? |
| **Learning potential** | How early and cheaply can the hypothesis be validated? |

Frameworks like **RICE**, **MoSCoW**, **Cost of Delay**, or **WSJF** can assist if the team understands their assumptions. No single formula fits every backlog; **false-precision scores** hide differences in risk and evidence quality. Use scorecards to inform conversation, never to replace accountable judgment.

### Step 6. Reorder and expose trade-offs

In Scrum, the **Product Owner** is accountable for effective Product Backlog management, including ordering. They consult Developers and stakeholders; others should not bypass them to interrupt the team just to “jump the queue.”

When reordering, state:

- Which item **moves up** and why?
- Which item **moves down, shrinks, or stops**?
- Which constraints **cannot be compromised**?
- What work is currently in progress and what is the switching cost right now?
- Who needs notice of impacts on expected delivery?

Priority shifts can affect release plans and external commitments. Transparent decisions highlight **concrete trade-offs** instead of silently expecting the team to cram extra work into the same time.

### Step 7. Verify outcomes after execution

Define tracking criteria **before or right when** starting the test:

- Goal: learners return to unfinished lessons more easily.
- Primary signals: same-session lesson continuation rate, time from platform open to resuming study.
- Guardrails: progress-save errors, unauthorized access, bounce rate, performance degradation.
- Review point: once sufficient data arrives across the target cohort—never declare victory from a handful of initial clicks.

An experiment can disprove a hypothesis and still deliver valuable learning. Update the **backlog based on observations**, rather than defending an outdated priority choice.

## 5. Numerical scenario: reordering a backlog from learner data

### 5.1. Initial state

Suppose the quarterly Product Goal is: **help more active learners complete the Intro to Java course**.

Three items were discussed before new data arrived:

| ID | Item | Initial Expected Value | Estimated Relative Effort | Initial Order |
| --- | --- | --- | ---: | ---: |
| A | Customize PDF certificate templates | Learners feel motivated to finish and share results. | 6 | 1 |
| C | Filter catalog by skill level | Beginners find fitting courses faster. | 4 | 2 |
| B | Reopen unfinished lessons | Learners return to paused lessons conveniently. | 5 | 3 |

**Note:** **6, 4, 5** are **hypothetical relative effort units**, not guaranteed person-days. The initial order is likewise illustrative to demonstrate decision-making.

### 5.2. New evidence arrives

After releasing the current version, the team observes and analyzes a defined user cohort:

- Usage data suggests **many learners start the course yet fail to return to unfinished lessons**, even though remaining content is accessible.
- In observation sessions, several learners **re-opened the catalog and hunted from lesson one**, missing the entry point to their active lesson.
- Support logged multiple questions about finding prior lessons.
- No data suggests **certificate template customization** increases completion among current learners.

This evidence justifies **prioritizing validation of hypothesis B**, though not yet claiming B guarantees higher course completion. The team verifies sample representativeness, tracking integrity, and alternative causes such as overly difficult content.

### 5.3. Proposed decision

The Product Owner talks with Developers and stakeholders, then evaluates:

| Item | New Information | Product Goal Assessment | Post-Review Order |
| --- | --- | --- | ---: |
| **B — Resume unfinished lesson** | Direct feedback and observation of friction resuming study. | Worth an early small slice to validate impact on active journey. | **1** |
| **C — Filter by skill level** | Still helpful; no new signal demanding urgent boost/drop. | Keep behind B unless a sharper bottleneck surfaces. | **2** |
| **A — Customize certificates** | Unverified impact on completion goal. | Deprioritize; could run a low-cost demand test before broad build. | **3** |

**Capacity trade-off:** suppose the team has roughly **10 available effort units** in the upcoming planning window. Under initial estimates, **A + C = 6 + 4 = 10**; after reordering, an alternative is **B + C = 5 + 4 = 9**, deferring A. Simple math exposes **opportunity cost**, yet does not guarantee B and C will both finish cleanly. Dependencies, uncertainty, skills, quality, and calendar time still matter.

If C later looks less valuable than expected, the team can pick **B first and re-evaluate** instead of committing to both B and C. The backlog can always be refined further.

### 5.4. Choosing a small slice for item B

A user story:

> As an active learner, I want to reopen my most recent unfinished lesson so that I can continue studying without searching from the start.

The first slice can scope to **one active course**, one device, and a clearly defined rule for “most recent unfinished lesson.” If the product already holds multi-device data, data consistency and safety constraints still apply; never use “small slice” to skip known data defects.

Example acceptance criteria:

```gherkin
Feature: Resume active course

  Scenario: Has an unfinished lesson
    Given Lan is logged in and enrolled in Intro to Java
    And Lan has started a lesson without completing it
    When Lan opens the course page
    Then Lan sees the "Resume Learning" option
    And it navigates to the exact unfinished lesson per agreed rules

  Scenario: No lesson started yet
    Given Lan is logged in and enrolled in Intro to Java
    And Lan has not started any lesson
    When Lan opens the course page
    Then Lan sees the "Start Learning" option
```

These scenarios only cover primary behavior. The team must also discuss **multiple unfinished lessons, multiple devices, delayed sync, expired course access**, or progress-saving errors. Cases affecting correctness and security within the current slice cannot be skipped.

### 5.5. Knowing whether the priority shift worked

Define monitoring criteria upfront, for example:

- **Journey metric:** percentage of active learners resuming unfinished lessons within the same session.
- **Ease of use:** time taken to reopen unfinished content.
- **Longer-term outcome:** study return rate and course completion over an agreed window.
- **Guardrails:** progress-save errors, wrong-lesson redirects, access-control incidents.

If post-test resume time drops while completion fails to budge, re-examine drop-off causes. Perhaps the core hurdle is **excessively hard content**, not finding lessons. The backlog then adapts again based on fresh data, avoiding declaring success merely for shipping a button.

## 6. Reordering while work is in progress

Shuffling a backlog looks cheap on a board yet gets costly when items are actively in flight. Stopping nearly finished work triggers context-switching overhead, unintegrated branches, queued tests, or technical risks.

Before interrupting active work, ask:

1. Is the urgency **real and verified**?
2. What is the harm of letting active work finish to quality standard?
3. Can the active item deliver user value soon?
4. Do we need to cancel work, renegotiate scope, or simply queue the new item next?
5. Does the team have capacity while protecting **Definition of Done** and sustainable pace?

| Situation | Usually Reasonable Response | What to Avoid |
| --- | --- | --- |
| Valuable idea, not urgent | Place next in backlog order; finish active work. | Stopping everything just because a request arrived. |
| Evidence of user friction needing verification | Run small test/survey first, then size implementation. | Pivoting whole team into a huge build before knowing root cause. |
| Confirmed severe incident | Trigger incident process with authorized owner; update affected plans. | Waiting for routine triage while harm continues. |
| Active item no longer creates value | Weigh continuation vs. stop costs; decide openly and clean up partial work. | Pushing on solely because effort was already spent. |
| Legal rule with firm deadline | Re-scope and align commitments to deadline; ensure compliance testing. | Treating mandatory constraints as endlessly deferrable ideas. |

**Past effort is a sunk cost.** It never makes continuing a bad path profitable. Yet the cost of **stopping or pivoting right now** is a real future cost to weigh. Separating both prevents stubbornness and knee-jerk thrashing.

## 7. Scrum: backlog flexibility while protecting the Sprint Goal

In **The Scrum Guide 2020**, the Product Owner is accountable for **effective Product Backlog management**, including developing and communicating the Product Goal and ordering Product Backlog Items. They may delegate tasks yet retain accountability.

The Product Backlog **adapts as the team learns**. However, distinguish **reordering the Product Backlog** from **changing work mid-Sprint**.

### 7.1. New info arrives before Sprint Planning

This is the ideal moment for the Product Owner to validate evidence and update backlog order. At Sprint Planning, the Scrum Team discusses value, crafts a Sprint Goal, and Developers plan work fitting capacity.

### 7.2. New info arrives mid-Sprint

Per the 2020 Scrum Guide:

- No changes are made that would **endanger the Sprint Goal**.
- **Quality does not decrease**.
- The Product Backlog is **refined as needed**.
- Scope may be **clarified and renegotiated with the Product Owner** as more is learned.

Thus, when new inputs arrive, Product Owner and Developers assess impact:

- **Non-urgent, outside Sprint Goal:** typically added to Product Backlog for upcoming Sprints.
- **Aligned with Sprint Goal and valuable:** work scope/details inside the Sprint may be renegotiated while preserving the goal.
- **Renders Sprint Goal obsolete:** the Product Owner has authority to **cancel the Sprint** per Scrum Guide. This is rare, not a routine response to every stray idea.
- **Unplanned incident:** handle according to severity and company policy while making Sprint impacts transparent.

For example, the Sprint Goal is “Learners can return to their active lesson accurately.” New data shows the current button is hard to spot; improving access still serves the Sprint Goal. Conversely, injecting an unrelated complex certificate system should not disrupt the Sprint automatically.

### 7.3. Sprint Review is a learning opportunity, not the only door

Sprint Review lets the Scrum Team and stakeholders inspect results, discuss environmental shifts, and decide next steps. Still, do not wait until Sprint Review to note critical feedback; user conversations and observations can happen continuously.

**Product Goal, Sprint Goal, and DoD** help teams balance adaptability with focus and quality. Agile demands neither rigid fixed-scope Sprints nor chaotic daily goal changes.

## 8. Kanban: absorbing new priorities without breaking flow

Kanban manages work via a **transparent workflow**, explicit policies, **WIP (work in progress)** limits, and flow metrics. A system can accept many requests yet deliver slowly if team members keep pulling fresh tasks instead of finishing active work.

Illustrative board:

```text
Proposed → Refined → Ready → In Progress → Verifying → Done
                              WIP ≤ 3       WIP ≤ 2
```

WIP limits are **illustrative**; tune them to team size and workflow.

When new evidence appears:

1. Record the proposal, source, and priority rationale.
2. Revisit order in the queue of items eligible to pull into the workflow.
3. **Respect WIP limits** and team capacity when deciding to start.
4. For genuine emergencies, follow an **agreed expedite policy** and expose effects on other items.
5. Inspect wait times, aging work in progress, and throughput to evaluate impact.

Some teams use **classes of service** or an *expedite* lane for special handling. This is an **optional team policy**, not a license for anything labeled “urgent” to shatter WIP limits and jump the line.

When a new request is important yet not an emergency, **putting it at the head of the pull queue** protects flow and avoids context-switching costs better than halting three nearly complete items.

## 9. Backlog, user stories, and XP after reprioritizing

Reordering only pays off if selected items can be built and verified reliably.

### 9.1. Refine user stories around new findings

An initial idea might be “Build cross-device progress sync.” Fresh evidence shows a simpler immediate hurdle: learners cannot see the **most recent lesson** on their current device.

Instead of forcing the large solution, the team starts with a smaller user story, clear acceptance criteria, and feedback evaluation. **Backlog refinement** splits items and clarifies value, risks, and dependencies as facts surface. Once tested, the backlog updates again.

### 9.2. Technical quality keeps priority changes affordable

**Extreme Programming (XP)** practices—automated tests, continuous integration, TDD, refactoring, and simple design—let teams change software behavior without breaking working parts.

A team that reprioritizes often yet spends weeks on manual regression tests or painful late merges loses responsiveness. **Foundational engineering work can rightly be top priority** when it cuts risk and shortens lead time for upcoming outcomes.

Still, never justify every technical wish with “it'll make us faster.” Pinpoint **which bottleneck**, what evidence shows impact, and how you will know delivery actually improved.

## 10. Communicating decisions so stakeholders stay aligned

Priority changes can shift expectations for customers, leadership, engineering, QA, and operations. Maintain a **concise decision note** sufficient for stakeholders to understand and challenge.

Illustrative template:

```text
Decision: Prioritize B - "Resume Learning" ahead of A - "Customize Certificates"
Review Date: [decision date]
Related Goal: increase course return and completion rates
Evidence: [data source, cohort, date, observations]
Confidence: [verified facts / remaining assumptions]
Options Considered: [minor navigation fix / experiment / full build]
Ordering Owner: [role or authorized person]
Trade-offs: A deferred; B scoped first to one course and fitting device
Impacted Commitments & Dependencies: [who, which milestone, which work]
Verification Metrics & Review Point: [outcome signals, guardrails]
Reversal Condition: [what evidence would disprove the hypothesis]
```

In communication, avoid saying “A no longer matters” when the truth is “B **carries higher expected value right now**.” That nuance prevents personal friction and keeps trust with whoever proposed A.

A brief message might say:

> “Based on learner observations and our goal to raise course completion, we are moving the ‘Resume Learning’ test ahead of certificate customization. We will deliver a small scope and watch return-to-lesson numbers; certificates shift to our next priority review. This deferral is logged in the backlog.”

**Transparency** does not mean universal instant agreement. The ordering owner listens, explains evidence, and welcomes grounded challenges.

## 11. Measuring the quality of reprioritization decisions

Separate three metric groups:

| Group | Usable Signals | Caution |
| --- | --- | --- |
| **Product value** | Return-to-lesson rate, completion rate, content-finding time, task satisfaction. | Never assume correlation proves causation; check context and cohort. |
| **Workflow** | Lead time, cycle time, WIP, throughput, work item age, blocked time. | Constant priority churn increases active WIP and drags out completion. |
| **Quality & learning** | New defects, operational incidents, hypotheses validated/disproven, data-driven next decisions. | Do not just count interviews or cards moved to the top. |

**Lead time** and **cycle time** require explicit workflow start/end markers. **Throughput** counts items completed per period; **WIP** measures active unfinished work. These describe flow, not whether business priorities were right.

### 11.1. Why track priority stability too?

Adaptive teams change priorities **for good reasons**, not to hit high churn rates. Reflect on:

- How many shifts were backed by **evidence** or confirmed constraints?
- How many items stopped mid-flight due to ungrounded whim?
- Were decisions logged and checked afterward?
- Did shifts raise WIP, defects, or context-switching costs?
- If priorities stayed frozen, did the team miss clear opportunities?

Rarely changing priorities might mean strong focus **or** stubborn rigidity. Frequent shifts might mean rapid learning **or** scattered direction. **Never use priority-change counts as a standalone performance metric.**

## 12. Common pitfalls

### 12.1. Reordering for the loudest voice

**Symptom:** senior titles automatically jump to the top regardless of goals or opportunity cost.

**Fix:** apply shared criteria—value, urgency, risk, evidence; the accountable product owner decides transparently.

### 12.2. Generalizing one comment into universal demand

**Symptom:** a single complaint triggers building a large feature for everyone.

**Fix:** size the affected group, cross-check metrics, consider limited tests. Still, severe-impact bugs need fixing even at low frequency.

### 12.3. Picking only by smallest effort

**Symptom:** team pulls easy items to inflate completion counts while hard core issues fester.

**Fix:** weigh value, urgency, and risk; use splitting to shrink uncertainty rather than using easiness as sole criterion.

### 12.4. Ignoring what gets displaced

**Symptom:** urgent tasks enter the Sprint/plan while original scope and dates stay untouched.

**Fix:** negotiate scope, order, and commitments explicitly; never mask opportunity costs with chronic overtime.

### 12.5. Treating priority as permission to skip quality

**Symptom:** newly prioritized work skips security tests, permission checks, or ops readiness.

**Fix:** protect DoD, mandatory constraints, and proportional risk checks. Shrink **functional scope**, never core safeguards within chosen scope.

### 12.6. Treating RICE or WSJF scores as absolute truth

**Symptom:** arguing over shaky numbers while ignoring sources and real impacts; high scores act as blind mandates.

**Fix:** expose assumptions, confidence, math, and exceptions; treat formulas as **discussion aids**. Safety or legal rules should never drop over low calculated scores.

### 12.7. Failing to verify after reordering

**Symptom:** an item moves up, ships, and nobody checks outcomes afterward.

**Fix:** set hypotheses and signals upfront; inspect post-test data and stay ready to deprioritize expansion if benefits don't show.

## 13. Applied exercises

### Exercise 1. Prioritizing with uneven evidence quality

An e-learning team has the Product Goal **reduce course drop-off**. Current Product Backlog order:

1. Customize certificate templates.
2. Add catalog filters.
3. Resume unfinished lessons.
4. Customize user avatars.

During the week, three signals arrive:

- **Signal X:** a director believes nicer avatars are needed because a competitor has them.
- **Signal Y:** usability observations show learners waste time hunting unfinished lessons; usage data also hints at return friction.
- **Signal Z:** a reproducible bug lets some learners view another account's progress.

Answer:

1. Which signal involves a **security constraint** potentially requiring immediate incident handling?
2. Which signal likely supports the Product Goal yet still needs causal validation?
3. Which signal is currently merely an **opinion / market hypothesis**?
4. Propose a revised work order and state **what gets deferred**.
5. How would you measure the outcome of prioritizing resuming unfinished lessons?

**Hint:** Z is a confirmed security exposure needing immediate appropriate response; Y merits prioritized validation tied directly to the goal; X needs problem discovery before investment. Final order still depends on impact, urgency, and real capacity. Competitor parity alone does not make X high value.

### Exercise 2. Finite capacity trade-offs

Suppose a team has **8 available effort units** for a cycle, with items estimated as:

| Item | Estimated Effort | Post-Review Expected Value |
| --- | ---: | --- |
| A — Customize certificates | 5 | Low to medium, unverified. |
| B — Fix path to unfinished lessons | 3 | High, backed by user observation. |
| C — Add duplicate-enrollment check | 2 | High if real bug affects data or users. |
| D — Advanced catalog filters | 4 | Medium, still uncertain. |

You may pick B + C plus a valuable slice of A or D **if splittable** at full quality; never assume half a feature equals half the value. Or pick B + C and hold buffer capacity for verification risk. Explain **why you chose it**, **what waits**, **when to review**, and **what signal would trigger another reorder**. There is no single arithmetic answer because value and dependencies carry uncertainty.

### Exercise 3. Scrum and Kanban in the same scenario

New evidence backs an emergent request right as an active item nears completion.

- If **mid-Sprint**, how do you use the Sprint Goal and negotiate with the Product Owner?
- If **managing flow via Kanban**, how do you inspect WIP, work item age, and pull policies?
- Under what conditions would you act immediately without waiting for the usual priority cadence?

**Hint:** separate genuine emergencies from opportunities that can wait; protect quality and decision rights; avoid constant context switching; for severe incidents, prioritize user safety and operations under proper response playbooks.

### Decision self-assessment table

| Question | Sign of a Sound Answer |
| --- | --- |
| Why reorder? | Clear evidence linked to product goals. |
| How confident? | Separates verified facts, assumptions, and validation plans. |
| What waits? | Opportunity costs and commitment impacts made explicit. |
| Who decides? | Decision rights and stakeholder communication specified. |
| When execute? | Accounts for active WIP/Sprint Goal, capacity, and urgency. |
| How evaluate success? | Outcome signals, guardrails, and review milestone defined. |

## 14. Core takeaways

- **An ordered backlog is a snapshot of current decisions**, updated as knowledge and conditions shift.
- **New evidence** comes from users, metrics, incidents, constraints, or engineering; weigh reliability, blast radius, and urgency.
- **Reprioritizing is a trade-off decision**: moving one item up usually pushes others down. State opportunity costs and commitment impacts openly.
- **Product Goal** anchors direction. **Scrum** pairs Product Owner accountability, Sprint Goal, and Increment; **Kanban** uses workflow policies and WIP to absorb change cleanly.
- **User stories, backlog refinement, and XP practices** turn updated priorities into small, quality slices yielding early feedback.
- **Measuring post-change outcomes** is mandatory for learning. Even a revised order can prove wrong and require further adaptation.

When receiving a new signal, do not ask only **“What must we do right away?”** Ask: **“How did this evidence change what we believe about value, and what is the smallest decision change sufficient to test what we just learned?”**

## References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — four Agile values, especially responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — welcoming changing requirements and early, frequent software delivery.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Goal, Product Backlog, Product Owner accountability, Sprint Goal, and in-Sprint rules.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — workflow, WIP, throughput, cycle time, and work item age.
