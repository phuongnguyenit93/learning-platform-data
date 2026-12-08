# Adjusting Policies, Engineering Practices, and Collaboration Based on Results

A team developing an online learning platform repeatedly misses its Sprint Goal. In every improvement meeting, everyone agrees to "communicate better" and "try to test earlier." Two weeks later, the board still holds many cards waiting for review, bug fixes pile up at Sprint end, and the **"Resume Learning"** feature cannot be shipped safely. The team holds many meetings, yet how they work never changes.

Another team starts with evidence: **review waiting time accounts for most of cycle time**, many work items are started concurrently, and learning-progress bugs only surface during end-of-cycle integration. They trial **capping WIP**, clarify when new work can be pulled, practice **early reviews and pairing**, and add **API-level automated checks** for checkpoint rules. After a sufficient observation window, they compare flow, defects, and learner experience, keeping helpful changes and adjusting what did not fit.

The difference lies in **outcome-driven improvement**: not just making promises, but forming a hypothesis, changing how work operates, inspecting evidence, and deciding what comes next. In Agile, adjustable levers include **working policies**, **engineering practices**, and **how people collaborate**. Continuous improvement balances all three to deliver software incrementally, get early feedback, protect quality, and create value.

This lesson belongs to the **Continuous Improvement** chapter of **AGILE_DEVELOPMENT**. Examples connect user stories, backlogs, Scrum, Kanban, Extreme Programming (XP), and workflow measurement; the goal is to help you **propose and verify small changes in the working system**, without copying rituals or blaming individuals.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain why **continuous improvement is an inspect-and-adapt loop**, not an action list from a single retrospective.
2. Distinguish three lever groups—**policy, engineering, and collaboration**—and understand their interdependencies.
3. Select a problem using **evidence on product outcomes, flow, quality, and sustainability** rather than the loudest opinion in the room.
4. Describe current state with **Definition of Workflow, explicit policies, WIP, work item age, cycle time, and throughput** when fitting the team's way of working.
5. Write a **testable improvement hypothesis** covering trial change, expected mechanism, metrics, guardrails, timeframe, and owner.
6. Adjust policies on **starting/finishing work, WIP limits, blocked-item handling, reviews, quality, and classes of service** based on need.
7. Choose engineering practices like **TDD, CI, API testing, code review, refactoring, feature flags, and frequent integration** to address specific defect classes or delays.
8. Improve collaboration via **swarming, pairing, clear decision rights, and alignment with the Product Owner and stakeholders**, avoiding pointless extra meetings.
9. Analyze a change experiment, spotting **unintended consequences, data variance, and limits of causal inference**.
10. Decide whether to **keep, adjust, revert, or test further**, sustaining the learning loop through Scrum, Kanban, or XP.

## 2. Continuous Improvement: Changing the Working System by Evidence

**Continuous improvement** (often linked to *Kaizen* thinking) is the process of spotting opportunities to improve, trying intentional changes, learning from results, and standardizing or adapting practices. Improvements can be tiny; what matters is **having a real feedback and decision loop**.

~~~mermaid
flowchart LR
    A["Observe outcomes<br/>and problems"] --> B["Form hypothesis<br/>of likely cause"]
    B --> C["Pick a small,<br/>safe change"]
    C --> D["Trial within clear<br/>scope and window"]
    D --> E["Measure outcome, flow,<br/>quality, guardrails"]
    E --> F{"What do results say?"}
    F -->|Good and credible| G["Keep / standardize<br/>and share"]
    F -->|Not good yet| H["Adjust / revert<br/>or test another hypothesis"]
    F -->|Insufficient data| I["Observe more<br/>or refine test"]
    G --> A
    H --> A
    I --> A
~~~

Not every change needs randomized trials or complex dashboards. A small collaboration agreement can be checked via blocked-item counts and member feedback. Still, the team must state **what is being solved and what evidence shows the change helps**.

### Three Questions Before Changing

1. **Which outcome is falling short?** E.g., data loss, users waiting too long, aging items, or recurring team overtime.
2. **What in the system might cause that outcome?** This is a **hypothesis**, never assumed proven upfront.
3. **What is the smallest change that can verify the hypothesis without unacceptable risk?**

Saying "everyone must be more proactive" defines no operational condition. A change like "for two weeks, whenever the review queue holds two PRs older than one working day, Developers prioritize reviews before pulling a new user story" **can be executed, observed, and adjusted**.

## 3. Three Lever Groups: Policy, Engineering, and Collaboration

| Change Lever | What Does It Adjust? | Concrete Examples | When Useful? |
|---|---|---|---|
| **Policies** | Explicit rules governing how work moves through the system | WIP limits, pull criteria, blocker handling, Definition of Done, review policy, service classes | When unfinished work piles up, priorities blur, queues grow, or decisions vary |
| **Engineering practices** | Ability to change, verify, integrate, and operate software safely | TDD, CI, API tests, refactoring, pairing, contract tests, DB migrations, monitoring | When bugs surface late, edits are brittle, builds break, integration drags, or production is fragile |
| **Collaboration** | Flow of information, accountability, support, and decisions among people | Product/engineering/QA discussing examples, swarming blockers, user discovery, clear ownership | When requirements are misunderstood, cross-dependencies stall, approvals wait, handoffs fail, or knowledge silos form |

**All three levers interact.** For instance, if code review clogs up:

- Adjust **policy:** cap queued PRs; agree on review priority criteria.
- Adjust **engineering:** shrink PR size; use CI/static checks so reviewers focus on hard design questions.
- Adjust **collaboration:** pair or swarm critical changes; designate backups when primary reviewers are away.

Merely telling reviewers to "go faster" without cutting WIP, adding automation, or spreading knowledge rarely clears the bottleneck.

### Changing All Three at Once Can Obscure Results

Sometimes changes must bundle because factors depend on each other, yet overhauling policies, pipelines, team structure, and tools all at once makes it nearly impossible to know **what actually made the difference**. Favor **one focused hypothesis**, specify minimal supporting tweaks so it can be tested safely, and watch side effects.

## 4. Which Results Should Guide Improvement?

In Agile, "results" mean more than ticket completion time. Examine at least four evidence layers:

| Evidence Layer | Question | Examples |
|---|---|---|
| **Product value / outcome** | Do users benefit from the change? | Rate learners reopen the right lesson, time to locate lesson, useful learning continuity |
| **Quality / safety** | Is software accurate, stable, and trustworthy? | Checkpoint errors, permission leaks, regressions, recovery time |
| **Flow / delivery** | How does work move through the system? | WIP, cycle time, throughput, work item age, blocked time |
| **Work-system health** | Can the team sustain its pace? | Overtime, constant interruptions, shared understanding, team sentiment |

A change can boost **throughput** while raising bugs escaping to production. That improvement may not be worthwhile. A lower-WIP policy may initially slow how many items are "started," yet raise how many items **truly reach Done** while lowering stress; measure real endpoints and guardrails.

### Output Does Not Automatically Equal Outcome

- **Output:** wrote 50 more tests, published a review rule, added two sync meetings.
- **Outcome:** progress bugs caught earlier, cycle time fell without hurting quality, priority decisions clarified faster.
- **Impact:** product more reliable, learners hit goals smoothly, team works sustainably.

An **engineering** metric proves capability to change; it does not by itself prove learners like or benefit from a feature. Link process improvements to **valuable Increments and user feedback**.

## 5. Diagnose Before Fixing: Symptoms, Hypotheses, Causes

Suppose a team sees "80% of user stories finish in the last two days of the Sprint." Many causes could exist:

- Oversized stories lacking end-to-end slices.
- Unclear backlog rules forcing Developers to wait on the Product Owner.
- Review/testing only pulled once "code complete."
- Flaky CI forcing repeated reruns.
- Unstable integration environment.
- Too many concurrent items relying on one specialist.
- Team marks Done in batches on Friday even when software finished earlier.

**A symptom does not identify a single cause.** Cross-check workflow data, direct observation, participant interviews, and concrete work examples.

### "5 Whys" Used as Prompts, Not Proof

~~~text
Symptom: Many stories miss Done until near Sprint end.
Why?     Many stories sit awaiting review.
Why?     Reviewers are simultaneously coding new features.
Why?     No agreement prioritizes finishing over starting new work.
Hypothesis: If we cap WIP and prioritize reviews by queue signals,
            story age and review wait time will drop.
~~~

This chain **is only a hypothesis model**. Reality might also involve huge PRs, missing reviewer rights, vague architecture rules, or slow CI. Never force "5 whys" down to "someone lacked ownership."

### One Way to Inspect Current State

1. Pick 8–15 recent work items **of the same type and workflow boundaries**, not just successful ones.
2. Record time spent in Doing, review, blocked, testing, and awaiting release.
3. Inspect distributions, not only averages; examine unusually old items.
4. Ask participants about decisions and dependencies that occurred.
5. Identify testable hypotheses and alternative explanations.

Never wield data as "evidence to prosecute." If you want honest blocker reporting, build **an environment that does not punish surfacing problems**.

## 6. Measuring Flow with Clear Definitions, Not Ticket Counts as Quality

In the Kanban Guide, the four core flow metrics are **WIP, throughput, work item age, and cycle time**. They help whether Kanban is the team's primary method or applied alongside Scrum.

| Metric | Practical Definition | How It Aids Improvement |
|---|---|---|
| **Work in Progress (WIP)** | Work items started but not yet at the Definition of Workflow endpoint | Spots overload and starting more than finishing capacity |
| **Throughput** | Work items completed in a measurement window | Tracks delivery capacity; requires consistent item sizing/definition |
| **Work item age** | Elapsed time an unfinished item has spent since starting | Flags stall risks **before** the item finishes |
| **Cycle time** | Elapsed time a finished item took from start to finish | Shows system latency and variation |

### Mini Example

Suppose four roughly comparable features finish with cycle times of **3, 5, 8, and 12 working days**.

- Mean: \((3+5+8+12)/4=7\) days.
- Median: \((5+8)/2=6{,}5\) days.
- One item taking 12 days reveals a **long tail** worth investigating.

If an in-progress feature is already **11 days** old, work item age helps **today**. No need to wait for completion to spot delay risk.

**Never conclude every future feature finishes in seven days.** The sample is tiny, variance is high, and features differ in size, dependencies, and risk.

### Measurement Paths Must Stay Consistent

If last week measured cycle time from "In Development" to "Done" and this week measures from "Ready" to "Released," figures are incomparable. Likewise, splitting one story into 10 technical tickets inflates throughput **without necessarily raising value**.

### Pairing Flow with Outcome

A team cuts delivery from 12 days to 6 days for a slice, yet the slice fails to help learners open lessons faster: **flow improved, product hypothesis needs revision**. Conversely, learners love a feature yet the team takes two months to ship a minor bug fix: **outcome is good, adaptability remains weak**.

## 7. Treating Explicit Policies as Operational Hypotheses

**Policies** are shared rules and expectations for handling work. In Kanban, they belong explicitly **in the Definition of Workflow**, covering work boundaries, states, transition rules, WIP control, and related agreements. Good policies are **easy to understand, observable, and adaptable**.

### Example Workflow Map

~~~mermaid
flowchart LR
    A["Ready<br/>clear enough to pull"] --> B["Developing<br/>WIP ≤ 2"]
    B --> C["Review/Verify<br/>WIP ≤ 2"]
    C --> D["Done<br/>meets clear criteria"]
    B -. "Blocked: visible<br/>and supported" .-> E["Resolve dependencies"]
    C -. "Blocked: visible<br/>and supported" .-> E
    E --> B
~~~

These are **illustrative policies**, not default WIP limits for every team. In larger teams or different work domains, numbers may or may not fit. Blocked items must stay visible; never "hide" them by shifting them to an uncounted column to make dashboards look pretty.

### A Good Workflow Agreement Answers

1. **Which work types enter the workflow?** User stories, bugs, incidents, or all?
2. **When does work start?** Clear entry criteria to pull into Doing?
3. **When does work finish?** Is "Done" code merged, Definition of Done met, or released?
4. **Where is WIP controlled?** Rules when a column is full?
5. **How are blocked items handled?** Who helps, when to escalate, are reasons logged?
6. **How does urgent work flow?** Does it interrupt everything or follow strict criteria?
7. **When is the policy reviewed?** Based on what outcomes do we keep or change it?

Clarifying rules reduces **ambiguity and constant renegotiation**, though excessive approval gates adding zero value create bureaucracy.

## 8. Trialing WIP and Pull-Policy Changes

Suppose a team regularly has 9 items in Doing, three people constantly switch contexts, and two items wait in review over four days. The team wants shorter time to Done.

### Change Hypothesis

> "If for three weeks we do not start new stories when Review/Verify is full, prioritize helping finish older items, and cap total workflow WIP appropriately, then story work item age will drop, cycle time tails will shrink, and throughput will not decline sustainably. Quality and overtime must not worsen."

### What to Do When WIP Hits the Limit?

- **Do not pull new work just so everyone has an assigned ticket.**
- Assist with reviews, testing, fixing CI, clarifying rules, and unblocking in-progress items.
- If unable to help due to missing skills, use pairing/knowledge sharing or clear systemic blockers.
- For genuine emergencies, follow **an agreed exception policy**, recording impact on other items.
- After the trial window, inspect data and feedback before locking in any WIP number.

### What to Measure?

| Signal | Pre-Trial | During Trial | What to Interpret |
|---|---|---|---|
| WIP over time | Many parallel items | Did it fall? | Fell from helping finish or from unlogged side work? |
| Work item age | Items > 10 days | Did old-item age fall? | Check items actually blocked |
| Cycle time distribution | Long tail | Did median/percentiles shift? | Never look only at mean |
| Throughput | Done item count | Steady/rising long-term? | Did item splitting change? |
| Rework / defects | Post-review/test bugs | Did they rise? | Quality is a guardrail |
| Team load | Context switching / overtime | More sustainable? | Ask practitioners and observe |

Never claim "low WIP is always better." Too tight a limit in an unclear workflow can cause idle waiting or choke urgent work; verify within **real capacity and demand variability**.

## 9. Adjusting Quality Policies: Clear "Done," Never Lower Standards

When work falls behind, a bad reflex is **shrinking the Definition of Done**, skipping tests, or calling "code complete" Done. That beautifies delivery charts while pushing risk onto users and later Sprints.

### Policies to Keep Distinct

| Policy | Appropriate Content | Common Mistake |
|---|---|---|
| **Definition of Done (Scrum)** | Quality commitment for the Increment; work must meet it to enter Increment | Weakening DoD to close tickets and hit targets |
| **PBI Acceptance Criteria** | Concrete conditions clarifying a need and verification | Treating them as replacing universal quality standards |
| **Definition of Workflow (Kanban)** | Clear boundaries, states, and policies moving work across flow | Assuming one workflow fits every work type |
| **Pull / review policy** | When to pull new work, review, and resolve blockers | Overly rigid rules causing idle waits or unclear ownership |
| **Release / deployment policy** | Who decides exposure, gates, and production safeguards | Confusing code merge with release and outcome |

### Example of Sound Improvement

**Before:** "Story is Done once PR is approved." Many checkpoint bugs surfaced later during integration builds.

**After analysis:** The team keeps quality intact while clarifying that relevant Increments need **unit/API regression tests, key integration checks, authorization controls, and verified business rules**, then tunes CI pipelines to run checks earlier.

**Key difference:** instead of adding late sign-off gates, quality verification moves **closer to implementation time** via automation, reviews, and example alignment.

## 10. Engineering Improvements Based on Real Defect Classes

Simply "doing TDD" or "adding CI" will not solve every issue. Put **the specific risk or delay type** ahead of tool selection.

| Evidenced Symptom | Technical Hypothesis | Practice Worth Trialing | Post-Trial Evidence |
|---|---|---|---|
| Business bugs recur after refactoring | Missing unit checks for small rules | TDD / domain unit regression tests | Fewer recurrences; CI catches sooner |
| API bugs surface only on staging | Missing early integration feedback | Contract / API integration tests in CI | Contract breaks caught pre-merge/release |
| Builds break often after days apart | Long-lived branches, late integration | Small integrations, reliable CI | Branch lifespan and build-fix times shrink |
| Huge PRs, painful to review | Too many changes bundled together | Vertical slices, frequent refactors/reviews | Review age and defect/rework improve? |
| UI shows false save success | Unverified async edge states | Component/API tests for success/pending/fail | Save-state bugs vanish within supported scope |
| DB migrations cause outages | Schema incompatible across old/new versions | Expand–migrate–contract, migration tests | Fewer deploy errors, smoother recovery |
| Deploys drag on repeated manual checks | Unautomated checks with clear oracles | Test automation and fitting pipelines | Deploy waits fall; quality gates pass |
| Bugs caught only in production | Weak observability / uncontrolled rollouts | Monitoring, smoke, canary, stop criteria | Faster incident detection and blast reduction |

### What Engineering Cannot Fix Instead of Product Work?

If learners ignore the Resume Learning button because **it solves no real need**, adding 1,000 unit tests adds zero value. When user goals are blurry, prioritize **user research, story mapping, business examples, and learning slices** before over-engineering architecture.

### Limits of Technical Metrics

High code coverage does not prove tests guard the right rules; commit or PR counts do not measure human productivity; high deploy frequency does not prove users gain value. Pair engineering metrics with **real quality and product outcome signals**.

## 11. CI, TDD, Refactoring, and Test Automation as a Learning Loop

A classic XP cycle combines **test-first / TDD**, CI, and refactoring:

~~~text
Clarify business rules with examples
      |
      v
Write automated check for understood behavior
      |
      v
Implement small change
      |
      v
Refactor under test protection
      |
      v
Integrate frequently, run CI
      |
      v
Receive feedback; uncover missing risks
      |
      '--> Add examples/checks and refine design
~~~

When authorization bugs surface at Sprint end, teams can choose **API authorization tests** instead of only adding heavy UI end-to-end tests. The goal is **earlier risk-aligned feedback**. Exploratory testing still probes unscripted conditions—especially real data, sessions, and permissions.

### Short Regression-Check Example

Suppose the product states: learners cannot view another account's checkpoints. An automated check might be framed in Gherkin:

~~~gherkin
Feature: Read only authorized learning progress

  Scenario: Learner cannot read another person's checkpoint
    Given account A has a checkpoint in course K
      And account B has no permission to read A's progress
    When B requests A's checkpoint via the API
    Then the system denies access per authorization policy
      And the response leaks none of A's checkpoint data
~~~

After automating critical checks, measure **pipeline feedback time, test stability, and escaped production defects**. If the suite turns flaky, Developers lose trust; the next improvement is **fixing test quality** rather than piling on more tests.

## 12. Improving Collaboration: Cutting Waiting and Context Loss

Many problems called "technical issues" actually stem from **how information or decision rights move**:

- Stories handed off with vague examples, leaving Developers waiting on the Product Owner.
- PRs understood by only one specialist, stalling queues whenever they are out.
- Testers see features only after coding finishes, catching rule misunderstandings late.
- Two teams share an API yet lack early contract-alignment cadences.
- One person juggles urgent tasks because everyone marks everything "high priority."

### Collaboration Agreements Worth Trialing

| Situation | Intentional Change | Expected Outcome |
|---|---|---|
| Requirements lack examples | **Three amigos** across business, dev, and test views before complex slices | Fewer mid-work questions; less misunderstanding rework |
| Single reviewer bottleneck | **Pairing / knowledge sharing**, backup reviewers, risk-based reviews | Review age falls without quality loss |
| Many items near Done yet unfinished | **Swarming** to finish one item instead of starting another | Work item age and WIP fall |
| Product Owner flooded with ad-hoc asks | Scheduled **backlog clarification** rhythm and priority channel rules | Fewer interruptions; clearer ordering |
| Cross-team dependencies surface late | Early **contract reviews** and named counterparts | Fewer integration bugs and approval waits |
| Many meetings, few decisions | Every meeting states purpose, expected output, and decision maker | Less meeting time; faster blocker resolution |

**Three amigos** does not require three separate job titles; it means combining **business, engineering, and quality perspectives**. Pairing does not replace all code reviews; swarming does not mean piling everyone onto one task unnecessarily. Choose according to **real bottlenecks**.

### Roles and Decision Rights Must Be Clear

In Scrum, the **Product Owner** owns maximizing value and ordering the Product Backlog; **Developers** decide how to turn PBIs into Increments meeting DoD; the **Scrum Master** supports team effectiveness and impediment removal. These accountabilities do not vanish when trialing a Kanban policy or XP practice.

A manager can clear organizational dependencies, protect capacity, and improve environments. Never require extra approval layers for tiny team tweaks merely "to manage improvement."

## 13. Selecting Changes with Testable Hypotheses

An **improvement experiment** must be concrete enough to evaluate, not a sentimental promise.

### Hypothesis Recording Template

~~~text
IMPROVEMENT ID:
  Short code linking decisions and evidence.

OBSERVED PROBLEM:
  Symptoms, data, and affected work types.

HYPOTHESIS:
  If we change [policy/engineering/collaboration] within [scope],
  then [measurable outcome] will improve because [mechanism].

BASELINE:
  Current level, observation window, metric definition.

CHANGE:
  Specific rule or behavior that shifts, and who executes it.

SCOPE & TIMEBOX:
  Work types, team, environment, and evaluation window.

SUCCESS / DECISION CRITERIA:
  Conditions to keep/adjust/stop; uncertainty level.

GUARDRAILS:
  Quality, security, user value, sustainability.

EVIDENCE COLLECTION:
  Metric sources, qualitative feedback, who cross-checks.

REVIEW DATE & OWNER:
  Who coordinates evaluation and holds which decision rights.
~~~

### Example of a Complete Hypothesis

> **Observation:** Learning-progress stories have a median review wait around three working days; many PRs only get reviewed near Sprint end.  
> **Hypothesis:** Whenever Review/Verify holds two items, Developers prioritize reviewing/pairing before pulling a new story, reducing review wait and open-item age while protecting quality.  
> **Scope:** Comparable PBIs over three weeks, excluding emergency production incidents from routine-story averages.  
> **Evidence:** Review wait time, work item age, cycle time, WIP, missed review defects, team feedback.  
> **Guardrails:** No rise in regressions or overtime; blocked items follow published policy.  
> **Decision:** After three weeks, inspect results, item-mix shifts, and coordination cost to keep, tune the WIP limit, or stop.

**A hypothesis need not be 100% exact upfront.** It must be **falsifiable or adjustable via evidence**. If workflow logging changes mid-trial, document the new rule rather than comparing mismatched numbers.

## 14. PDCA and the Empirical Improvement Loop

**Plan–Do–Check–Act (PDCA)** reminds teams that **improvement plans are hypotheses** requiring execution, verification, and result-based action.

| PDCA Step | Question | Review-Policy Example |
|---|---|---|
| **Plan** | What problem, why it happens, what to change, how to measure? | High review age; hypothesize finishing priority ahead of new pulls helps |
| **Do** | Trial change within chosen scope and window | Two weeks applying WIP cap and pairing on tough PRs |
| **Check** | Does real evidence support or refute the hypothesis? | Compare work item age, cycle time, rework, and team sentiment |
| **Act** | Keep, adapt, discard, or test next? | Keep rule if helpful, tune threshold if causing waits, update written policy |

### "Check" Is Not Checking to Prove Yourself Right

Seeking only confirming evidence can blind teams to **faster reviews causing more escaped bugs**. During Plan, specify **failure conditions / guardrails** upfront so interpretation cannot shift after seeing results.

### "Act" Must Produce Real Change

A retro noting "improve review process" without agreements, owners, check cadence, or adoption decisions leaves PDCA **unclosed**. One small action trialed immediately beats 15 unowned ideas.

### When to Trial More Broadly?

Once a rule shows positive signals on one work type, **gradually expand to others** with fitting metrics. Never assume an agreement good for UI stories automatically fits **severe incidents** or dependency-heavy database migrations.

## 15. Deciding Which Lever to Pull First

Facing a symptom, several improvements may sound plausible. Rather than choosing by tool preference or title, inspect **hypotheses about where delay or error originates**.

| Symptom | Plausible Hypothesis | Lever to Trial | Expected Signal | Guardrail |
|---|---|---|---|---|
| Stories wait long for review | Excessive WIP and no finishing priority | **Policy:** pull/WIP, review escalation | Review age / cycle time fall | Defects do not rise |
| Reviews stay slow despite low WIP | Huge PRs, hard-to-follow edits | **Engineering:** smaller PRs, refactors, CI checks | Review duration / rework fall | Avoid slicing too thin without context |
| Only one person can approve | Knowledge silo, missing backup reviewers | **Collaboration:** pairing, shared knowledge, clear ownership | Blocked time drops | Preserve technical rigor |
| Builds green yet integration fails late | Missing contract / integration checks | **Engineering:** CI and risk-based API tests | Bugs caught before late environments | Tests reliable and fast enough |
| User story understanding keeps shifting | Missing examples and early alignment | **Collaboration:** three amigos, business examples | Rework and clarification waits fall | Avoid turning refinement into endless meetings |
| Team constantly interrupted by incidents | Unclear expedite / urgent policy | **Policy + collaboration:** triage, strict expedite, rotating on-call | Fewer unnecessary breaks; fast incident response | Real critical incidents stay top priority |
| Rare releases due to manual checks | Missing automation and verification | **Engineering:** pipeline, versioned artifacts, smoke checks | Deploy waits fall | Production safety preserved |
| Learners ignore new feature | Real need unsolved | **Product + collaboration:** discovery, hypothesis testing | Task success / outcomes rise | Avoid harmful click optimization |

**Policy tweaks cannot substitute for engineering skill**, nor can engineering fix ambiguous prioritization. Equally, holding bigger meetings will not cure a flaky pipeline without time and ownership to fix tests.

### Never Optimize Locally at the Expense of the Whole System

For example, forcing reviewers to reply within one hour cuts **review wait time**, yet prevents reviewers from finishing their own tasks due to constant context switching. **End-to-end cycle time**, review quality, and team health may all worsen.

Measure **end-to-end results** and downstream impact, not a single column in isolation.

## 16. Reading Before–After Data from an Improvement

Suppose a team trials finishing-priority policies and CI review checks. **Illustrative** figures under identical story definitions and workflow boundaries:

| Metric | Prior Period | Trial Period | Interpretation |
|---|---:|---:|---|
| **Median cycle time** | 9 working days | 6 working days | Signal of faster delivery; check distribution and item mix |
| **Average WIP** | 11 items | 6 items | Less unfinished concurrent work |
| **Median review wait** | 3 days | 1 day | Matches hypothesis that review bottleneck eased |
| **Throughput** | 13 stories / 3 weeks | 14 stories / 3 weeks | Roughly comparable; low count and mix differs |
| **Notable regressions** | 2 cases | 1 case | Too few to claim reliability rose |
| **Overtime** | Heavy late-cycle | Lower per reports | Verify hours data and sustainability sentiment |

### How Not to Conclude

> "The WIP policy cut cycle time by exactly 33.3% and definitely halved bugs."

That overreaches: unknown whether **story types, complexity, holidays, staffing, or defect sources** differed. Two bugs vs. one bug is far too small for meaningful defect-rate claims.

### Cautious Interpretation

> "During the three-week trial, WIP and review wait fell; median cycle time was lower and throughput showed no drop. Signals align with the hypothesis that finishing priority aids flow. Still, sample size is small and work mix may differ. The team proposes keeping the agreement one more cycle while watching cycle-time distribution, bug classes, and practitioner feedback."

**Good outcomes do not demand absolute causal proof**, yet require enough honesty to choose next steps with acceptable risk.

### Separating Absolute and Relative Change

Median cycle time dropping from **9 to 6 days** is an absolute drop of **3 days** and roughly \(3/9\times 100\%\approx33{,}3\%\) arithmetically. That does not mean **every item** moved 33.3% faster, since each period holds a different item set and distribution.

## 17. Case Study: Tuning Three Levers for the "Resume Learning" Feature

This is a **hypothetical scenario** for an online-learning platform team. Dates and metrics teach decision-making rather than representing live project research.

### 17.1. Context and Symptoms

The team has eight Developers, one Product Owner, and one Scrum Master; testing, design, and ops capabilities collaborate as needed. They want to deliver the flow **learners reopen their exact lesson where they left off**.

In the past two Sprints:

- Many stories started early yet reached Done only at Sprint end.
- Reviews relied on one person who understood learning progress.
- UI and API evolved separately, integrating right before demo.
- Authz and checkpoint bugs surfaced only on staging.
- The Product Owner kept getting questions like "If a learner has two checkpoints, which wins?" right as code finished.
- Test learners needed many steps to return to their lesson.

### 17.2. Clarifying Together Instead of Blaming

The team picks one user story: "As a learner with an in-progress lesson, I want to reopen it from the course page so I don't hunt manually."

They trace flow on similar stories, inspect bugs, and observe several learner tasks. Hypotheses emerge:

1. **Policy:** too many stories Doing at once; no pull rule when Review/Verify fills.
2. **Engineering:** automated tests hit happy paths only; missing API checks for permissions and invalid checkpoints.
3. **Collaboration:** business examples discussed only at acceptance; single reviewer dependency.
4. **Product:** the Resume button may confuse learners even when the API works.

They pick **a small, connected bundle of tweaks** for this flow rather than reorganizing the whole company.

### 17.3. Trial 1 — Adjusting Flow Policy

**Change:** pull new stories only while finishing capacity exists; when Review/Verify holds two items, Developers prioritize reviewing and clearing dependencies. Blocked items remain visible and are discussed at Daily Scrum.

**Evidence:** WIP, work item age, review wait, and throughput over three weeks; log every urgent breach of limits.

**Guardrails:** never skip critical reviews; never require overtime.

**Hypothetical result:** review queues shrank, yet Developers sometimes waited on whoever understood checkpoint rules. The team realized **WIP limits alone do not cure domain knowledge gaps**.

### 17.4. Trial 2 — Adjusting Engineering Practices

**Change:** Developers push checkpoint/authz checks down to unit and API layers, integrate UI–API in small slices, run CI per change, and clarify pending/saved/error states.

**Evidence:** API bugs caught pre-staging, build time and flakiness, post-integration regressions, time to Done.

**Guardrails:** green CI must keep mandatory tests; never cut security checks for pipeline speed.

**Hypothetical result:** a test caught UI displaying "Saved" before request confirmation. Fixing the logic and adding a regression check lowered progress-loss risk.

### 17.5. Trial 3 — Adjusting Collaboration

**Change:** before starting progress-related features, Product Owner, Developers, and testing experts supply examples:

- If no checkpoint exists, what happens?
- If the lesson is already complete, what does "resume" mean?
- When two tabs save concurrently, what is the conflict rule?
- If learning access expired, can the lesson open?

A second Developer pairs with the progress specialist to spread understanding and cut reviewer bottlenecks.

**Evidence:** stories blocked by unclear rules, expectation-mismatch rework, review wait times, participant feedback.

**Hypothetical result:** examples clarified upfront, fewer big rewrites late in coding; short, purposeful syncs.

### 17.6. Verifying Product Outcomes

Once the Increment meets quality standards, the team tests with eligible learners and measures:

| Outcome Layer | Needed Data | Interpretation |
|---|---|---|
| **Flow** | WIP, cycle time, throughput, work item age | Can the team deliver new slices faster? |
| **Quality** | Checkpoint bugs, authz, regressions, ops incidents | Did faster flow cause harm? |
| **Product outcome** | Rate opening right lesson, time to resume, task observation | Do learners truly benefit? |
| **Sustainability** | Context switches, overtime, knowledge sharing | Is the pace maintainable? |

If flow improves yet learners struggle to recognize the button, **change the product solution**—do not keep tuning reviews. If outcomes rise yet an authz bug occurs, **protect quality** rather than trading safety for satisfaction.

### 17.7. Capturing Lessons into Updated Policies and Backlog

After trials, the team can:

1. Keep **finishing priority and sensible WIP** in the Definition of Workflow.
2. Add **mandatory regression checks** for checkpoints/authz into quality policy/DoD.
3. Keep short **business-example alignments for complex-state stories**, without forcing every tiny ticket into hour-long meetings.
4. Test improved button labels/placement with users and check outcomes.
5. Pick **one next improvement hypothesis** from data, avoiding dozens of unowned items.

**Takeaway:** worthwhile improvement is not changing everything at once—it is **making grounded edits, inspecting flow–quality–outcome broadly, and keeping what genuinely helps**.

## 18. In Scrum: Linking Improvement to Sprint Review and Retrospective

Scrum rests on **transparency, inspection, and adaptation**. **Sprint Review** inspects Sprint outcomes and Product Goal progress with stakeholders; **Sprint Retrospective** finds ways to lift Scrum Team quality and effectiveness.

### What Do Events Support?

| Feedback Point | Improvement Question | Example |
|---|---|---|
| **Sprint Planning** | Any capacity/risk limits to reach the Sprint Goal? | Does Resume Learning need authz tests upfront? |
| **Daily Scrum** | What blocks Sprint Goal progress, and how must plans adapt? | Two stories await review; Developers swarm/unblock |
| **Sprint Review** | Do Increment and feedback show the product builds value right? | Learners miss the button; Product Backlog adjusts |
| **Sprint Retrospective** | What in quality, collaboration, or process must change? | High review age; trial pull policy and pairing |
| **Anytime Mid-Sprint** | Does new evidence demand immediate action? | Broken CI or authz bug fixed immediately |

The Scrum Guide neither requires Retrospective to yield **exactly one** action nor forces changes to wait until Sprint end. High-impact improvements are addressed **promptly when fitting**; selected items can enter the next Sprint Backlog.

### Never Turn the Sprint Goal into a Do-or-Die KPI

A Sprint Goal aligns Developers on a shared objective; **Definition of Done** protects Increment integrity. If safety risks keep work from Done, never weaken quality just to "pass the Sprint."

If Sprint Review exposes flawed product assumptions, the Product Owner **reorders the Product Backlog**. If Retro reveals workflow flaws, the Scrum Team adapts policies or engineering. **Product and process feedback loops must talk to each other**, not sit in isolated reporting silos.

### Concrete Retro Action Example

**Insufficient:** "Improve reviews."

**Better:** "Next Sprint, whenever two PRs sit in Review/Verify, Developers check queues before starting new stories; log review wait time, work item age, and missed review defects. At next Retro, decide whether to keep or tune."

## 19. In Kanban: Adjusting Policies Around Workflow

Kanban aims to **optimize value flow** by defining and visualizing workflow, controlling WIP, actively managing work items, and improving continuously. Kanban does not require Sprints, new management titles, or one fixed board across all teams.

### Definition of Workflow Makes Policies Observable

A useful workflow specifies:

- Value units / work items and start–finish points.
- Real states and transition rules.
- How **WIP is controlled**.
- **Explicit policies** for pull, review, blocked, expedite, and quality.
- A **Service Level Expectation (SLE)** if used: expected timeframe to finish a work item at **a given probability**, backed by historical data or stated estimates.

### SLE Is Not a Hard Deadline

Hypothetical example:

> "For standard small features, we expect **85%** of work items to complete within **10 working days** from starting per Definition of Workflow."

This is a **probabilistic statement** guiding work-item-age management and expectations, not a guarantee every item finishes on Day 10. If an item hits Day 9, check risks, dependencies, and help before it stalls further.

### Feedback Loops That Help

| Adaptive Activity | Question | Useful Data |
|---|---|---|
| **In-progress work check** | Which item is blocked or aging; who helps first? | WIP, work item age, blocked reasons |
| **Replenishment** | What should be pulled when capacity opens? | Value, risk, work type, WIP |
| **Service delivery review** | How well does service meet expectations? | Cycle time, throughput, SLE, variation |
| **Operations review (if multi-stream)** | Where do cross-system bottlenecks sit? | Cross-team clogs, quality, demand/capacity |
| **Improvement workshop** | Which policy should we trial changing? | Trend data, concrete cases, guardrails |

These cadences are **optional as needed**, never mandatory Kanban-named meetings added to calendars. The aim is **updating policies from real flow signals**, not inventing reporting ceremonies.

### When Workflow Changes, Is Old Data Comparable?

If "Done" shifts from **code merged** to **Increment passing quality gates and ready to release**, throughput and cycle time change by **definition**, not necessarily capability. Log the policy-change date, annotate charts, and compare only across matching boundaries/units or adjust properly.

## 20. In XP: Increasing Ability to Change Safely

XP highlights engineering practices and tight feedback loops: **TDD/test-first, continuous integration, refactoring, pair programming, simple design, and small releases**.

| Improvement Need | XP Practice That Helps | What to Measure |
|---|---|---|
| Risk of breaking rules on edits | Test-first / TDD and regression tests | Regressions, fix costs, feedback speed |
| Late integration | Continuous Integration | Build reliability, early integration catches |
| Hard-to-change code | Test-protected refactoring | Cycle time for similar edits, rework |
| Single-person knowledge silo | Pair programming / knowledge sharing | Blocked time, review age, cross-supportability |
| Slow user feedback | Small releases and valuable slices | Time from hypothesis to exposure and outcome |
| Over-engineered design | Simple design + need-based checks | Cost of change, needless scope, defects |

**Never enforce TDD as a blind slogan for every task.** Sometimes teams must explore domain models, devices, or UI before an oracle exists; use timeboxed spikes, prototypes, exploratory testing, or integration probes. Once rules stabilize, automated tests guard future edits safely.

### Engineering Improvement Needs No Framework Overhaul

A Scrum or Kanban team can practice TDD, CI, pairing, and small releases without "converting the whole company to XP." Verify compatibility with ownership/review norms, especially how shared code edits are governed.

## 21. Organizational Bottlenecks: When One Team Cannot Fix It Alone

Not every bottleneck sits inside one Scrum Team's authority. Examples:

- Shared staging environments constantly break.
- Deployment permissions require multi-department sign-offs with fuzzy criteria.
- Only one person holds commit rights for a platform service.
- Product priorities get reshuffled daily by multiple executives.
- HR evaluations reward individual ticket counts, discouraging swarming.
- Security, ops, or UX research capacity is missing for high-risk work.

### Handling Cross-Team Dependencies

1. **Evidence dependencies and impact:** how long items wait, defects/quality, and user impact.
2. **Separate what the team can fix** from what needs external authority.
3. **Name an organizational owner** for clearing bottlenecks instead of merely writing "waiting external."
4. **Trial bounded changes:** environment booking, early contract reviews, self-service pipelines, clear policies.
5. **Check system-wide effects:** does speeding up one team clog another?
6. **Publish forecast/value impacts** rather than hiding dependencies off-board.

### Approval-Policy Example

If an ops group must inspect deploys, trial:

- Standardizing artifacts and evidence for fast, consistent approvals.
- Automating checks with crisp oracles and audit trails.
- Classifying routine vs. high-risk changes while honoring real obligations.
- Tracking **deploy wait time, change failure rate, recovery time, and actual quality**.

Never bypass **legally or contractually mandatory approvals** just to beautify flow charts. Cut **waste and ambiguity** while protecting legitimate constraints.

## 22. Safe Change: Experiment Bounds, Guardrails, and Reversibility

Not all improvements are harmless probes. A new rule might slow incident response; a fast pipeline might ship bad code sooner; mandatory 100% pairing might burn capacity on trivial tasks.

### Classifying Before Testing

| Change Class | Example | Risk Mitigation |
|---|---|---|
| **Easy to reverse, small impact** | Tweak Daily Scrum prompts, cap PR review queue at two | Short timebox, state goal, check sentiment |
| **Affects multiple people or workflow** | Change pull rules, reviewer duties, handoff schedules | Align affected parties, publish policy, stay adaptable |
| **Affects quality / production** | Skip a check, auto-deploy, edit data schemas | Safety review, quality gates, controlled env test, rollback/roll-forward |
| **Touches security / compliance** | Alter approval rights, learner logging rules | Proper authority, legal/privacy controls, audit trail |

### Sample Improvement Guardrails

A trial to "bring reviews under one day" must state:

- **Never skip authorization checks or key quality gates.**
- Never rely on sustained overtime to hit target numbers.
- Never overload one single reviewer.
- Never degrade high-severity incident handling.
- If serious risk appears, **stop the trial immediately** without waiting for Retrospective.

### When to Revert?

**Pre-decide** triggers for reverting or revising an experiment. If a new policy spikes production defects, leaves affected people unsupported, or drives blockers underground, pause or adjust right away.

Not everything rolls back cleanly: data migrations or ownership shifts leave side effects. Thus **ease of reversal** is a key criterion when selecting initial probes.

## 23. Designing Check Cadences and a Minimal Dashboard

An effective improvement system knows **when data is mature enough and who can act**. Checking dashboards hourly will not speed up D7 retention; waiting until Sprint end to react to data loss is far too late.

### Suggested Feedback Cadences

| Trigger / Cadence | What to Inspect | Decision |
|---|---|---|
| **Immediately on high risk** | Wrong authz, data loss, critical build fail, incident | Halt rollout, restore safety, notify, investigate |
| **Daily or during flow checks** | Work item age, WIP, blocked items, review queue | Swarm, unblock, adjust pulls before items age |
| **Each short delivery cycle** | Cycle time, CI health, integration bugs, slice results | Tune practices, tests, and deployment |
| **Sprint Review / product check** | Increment, near outcomes, stakeholder observations | Adapt Product Backlog and discovery goals |
| **Sprint Retro / improvement review** | Change hypothesis, evidence, guardrails, team feedback | Keep, adjust, stop, or test next |
| **After sufficient cohort window** | Meaningful learning retention, long-term impact | Reassess Product Goal direction and investment |

### Compact Management View

| Question | Metric / Source | Window | Who Uses It |
|---|---|---|---|
| Did learners benefit? | Task success, time-to-resume, learner feedback | Per exposure / cohort | Product Owner and Scrum Team |
| Is the feature reliable? | Checkpoint bugs, security checks, incident logs | Continuous and post-release | Developers, security / ops |
| Does work reach Done? | WIP, age, cycle time, throughput | Daily / weekly | Flow participants |
| Did policy trial work? | Review wait + flow/quality guardrails | Defined trial window | Scrum Team / improvement group |
| Is pace sustainable? | Team feedback, overtime, specialist bottlenecks | Fitting cycle | Team and org supporters |

**Few purposeful metrics** beat dozens of ignored dashboards. Every metric requires agreed **units, start/finish points, sources, and interpretation limits**.

### One-Page Decision Log

~~~text
IMPROVEMENT:
  [Change name]

PROBLEM & BASELINE:
  [Real situation, measurement rule, data sources]

HYPOTHESIS:
  [If X then Y because Z]

TRIAL SCOPE:
  [Work types, team, timebox, collaborators]

EVIDENCE:
  [Flow, quality, outcome, sustainability, exceptions]

LIMITATIONS:
  [Small sample, work mix, unexpected events]

DECISION:
  [Keep / adjust / revert / test more] and rationale

NEXT ACTION:
  [Owner, specific change, next review date]
~~~

Logs need not be formal documents; a backlog improvement card works well. What matters is **auditability of what was tried and learned**, not form counts.

## 24. Anti-Patterns Turning "Continuous Improvement" into Theater

### 24.1. Repeating "Communicate Better"

Fails to specify who discusses what, when, for which decision. **Fix:** trial a concrete agreement like clarifying business examples before starting complex stories; track clarification waits and rework.

### 24.2. Ten Action Items Every Retrospective

Lots of ideas with zero execution capacity. **Fix:** pick one or a few high-impact hypotheses, keep small, attach owner, timebox, and check date; defer the rest.

### 24.3. Changing Policies Without Telling Practitioners

Board WIP limits disagree with daily behavior; everyone defines "Done" differently. **Fix:** publish rules, walk through examples, define exceptions and review date.

### 24.4. Optimizing Done Ticket Counts

Team splits each story into tiny tasks to raise throughput. **Fix:** track consistent value units, cycle time, quality, and product outcomes.

### 24.5. Lowering Definition of Done to Hit Sprint Goals

Pushes bugs into the future and fakes pretty charts. **Fix:** adjust scope, priority, and capacity; protect mandatory quality criteria.

### 24.6. Demanding 100% Busyness

Nobody has slack to review, swarm, learn engineering, or handle incidents. **Fix:** manage WIP around flow, prioritize finishing; watch waiting and context switching.

### 24.7. Imposing Identical WIP Limits Across All Teams

Needs, work types, team sizes, and dependencies vary. **Fix:** start from each system's own data, trial, and update numbers by results.

### 24.8. Changing Everything Together and Claiming Proven Causes

Cannot separate policy, test automation, or staffing shifts. **Fix:** state the full change bundle, alternative explanations, keep conclusions modest, and test iteratively.

### 24.9. Ranking Individuals with Metrics

Encourages ducking hard tasks, hiding blockers, and withholding help. **Fix:** measure systems; never reward/penalize individuals by story points, throughput, or bug counts.

### 24.10. Measuring Flow Only, Ignoring User Value

A team ships useless features super fast. **Fix:** review product outcomes and feedback alongside delivery metrics.

### 24.11. Measuring Outcomes Only, Ignoring Quality

Conversion rises alongside silent data corruption. **Fix:** mandatory guardrails tracking reliability, privacy, and security.

### 24.12. Expecting a New Tool to Cure Culture

A new board or CI server cannot fix fuzzy accountability, fear of reporting bugs, or unclear decision rights. **Fix:** repair agreements, safety to surface blockers, and support capacity alongside right-sized tools.

### 24.13. Keeping Harmful Practices Due to Politics

Leadership backed a policy so nobody admits it increased waiting. **Fix:** set adjust/revert conditions before testing and log negative feedback.

### 24.14. Treating Short-Term Gains as Causal Proof

Cycle time fell during a quiet week with few incidents or seasonal user dips. **Fix:** check work mix, distribution, and longer windows; state confidence honestly.

### 24.15. Waiting Until Sprint End for Severe Bugs

Wrong authorization or data loss demands immediate action. **Fix:** maintain escalation paths, quality gates, and risk-tiered incident response.

### 24.16. Adding Meetings "To Be More Agile"

More meetings do not prove better collaboration and often slow work. **Fix:** every cadence needs clear purpose and decisions; cut redundant meetings producing no info or action.

### 24.17. "Finish the Entire Improvement Backlog"

An improvement backlog is a **prioritized set of hypotheses**, not a commitment to build every idea. **Fix:** inspect what actually limits value and match capacity.

### 24.18. Closing Issues on Code Fix Alone

Bugs can return or leave users unrecovered. **Fix:** distinguish code fix, verification, deploy, data repair, monitoring, and outcome; report only what is verified.

## 25. 75–90 Minute Workshop: Adjusting Practices by Evidence

This is a **simulated workshop**, not a mandatory Scrum, Kanban, or XP event.

**Scenario:** An online learning platform wants to ship Resume Learning safely, yet stories queue for review and bugs surface at Sprint end. Watch three result layers: **flow, quality, and learner value**.

| Step | Suggested Time | Activity | Output |
|---|---|---|---|
| **1. Pick one problem** | 10 min | Inspect workflow data, bugs, user feedback | Blameless problem statement |
| **2. Form hypotheses** | 10 min | Use 5 Whys or flow mapping; list explanations | 2–3 testable hypotheses |
| **3. Choose lever** | 15 min | Classify policy, engineering, collaboration | Focused change, rationale, limits |
| **4. Design experiment** | 15 min | Write baseline, scope, timebox, owner, guardrails | Improvement experiment card |
| **5. Simulate edge cases** | 10–15 min | Roleplay blocked items, broken CI, urgent asks | Concrete reaction rules, exceptions |
| **6. Assess hypothetical data** | 10–15 min | Compare before/after flow and quality | Reasoned decision and inference limits |
| **7. Standardize and share** | 5–10 min | Update policy or next steps | Owner, check milestone, reporting info |

### Workshop Data Provided

| Observation | Pre-Trial | Post-Trial |
|---|---:|---:|
| Median review wait time | 3 days | 1.5 days |
| Median cycle time | 9 days | 7 days |
| Average WIP | 10 items | 7 items |
| Throughput in 3 weeks | 12 items | 13 items |
| Notable-impact defects | 1 case | 2 cases |
| Team feedback on context switching | High | Lower |

**Mandatory question:** Should the team keep the new policy immediately when flow improved yet notable defects went from one to two? Check **defect types, risk, sample size, causes, and quality guardrails**; never declare success or failure from one small count alone.

### Workshop Completion Criteria

1. One **evidence-backed problem statement** avoiding personal judgment.
2. Selected change ties clearly to a **suspected causal mechanism**.
3. Policy/engineering/collaboration change concrete enough to execute.
4. Explicit **baseline, metrics, guardrails, timebox, and owner**.
5. At least one **alternative explanation** for trial results.
6. Decision **matched to confidence level** with clear next steps.

## 26. Self-Check Exercises and Hints

### Exercise A — Classifying Levers

Classify these proposals:

1. "When Review/Verify holds over two items, Developers prioritize finishing them before pulling another story."
2. "Add API contract tests to CI verifying progress-access permissions."
3. "Product Owner and Developers align on business examples before building multi-state stories."
4. "Every team must report daily commit counts."
5. "Pair programming on a module understood by only one person."

**Hint:** (1) mainly **policy**; (2) **engineering**; (3) **collaboration**; (5) **collaboration combined with engineering**. (4) lacks an improvement goal and risks turning into hollow activity metrics.

### Exercise B — Writing a Falsifiable Hypothesis

A team finds many UI–API integration bugs near Sprint end. Fill in:

~~~text
Problem: ...
Cause hypothesis: ...
Policy/engineering/collaboration to trial: ...
Timeframe and scope: ...
Primary metric: ...
Guardrails: ...
Keep/adapt/stop criteria: ...
~~~

**Hint:** trial contract tests and early vertical-slice integration; track time from coding to defect catch, escaped integration bugs, and cycle time. Never use "add 100 tests" as the sole value metric.

### Exercise C — Using Work Item Age

A workflow has an SLE expecting 85% of routine features Done within 10 working days. One in-progress feature is 9 days old, blocked waiting on a learning-permissions rule confirmation.

1. Has the feature definitely breached SLE yet?
2. What should the team do today?
3. If policy says "pull more work so nobody sits idle," what happens?
4. What data is needed when reviewing the improvement?

**Hint:** SLE is probabilistic, not a promise on every item; engage decision authorities, inspect the blocker, prioritize finishing, and avoid inflating WIP needlessly.

### Exercise D — Analyzing Before/After Changes

After three weeks lowering WIP, throughput rose from 12 to 14 items and median cycle time fell from 8 to 6 days. Yet a new data incident occurred.

1. Can you claim lowering WIP **caused** the improvement?
2. How must the data incident be triaged/investigated?
3. When should the policy be kept, stopped, or adjusted?
4. If post-trial items were smaller than baseline items, how is comparison affected?

**Hint:** separate **observed differences** from **causal inference**. Data safety is a guardrail; a severe incident may demand immediate action even when flow metrics look great.

### Exercise E — Choosing Across Policy, Engineering, and Collaboration

Three progress stories each waited two days for one person to check schemas; meanwhile CI fails often from order-dependent test data.

Propose:

- One policy tweak surfacing and shrinking queues.
- One engineering change making CI reliable.
- One collaboration change cutting single-person dependency.
- Two flow metrics and two quality/guardrail metrics.
- One sign showing the changes add unjustified overhead.

**Hint:** review age / work item age, WIP, flakiness, integration bugs, overtime, and data rules. Never measure success by continuous busyness.

### Exercise F — Effective Sprint Retrospectives

At Retrospective, 12 plausible changes are raised, yet capacity allows trialing only one small change next Sprint.

1. Which criteria guide prioritization?
2. Who owns flow issues vs. Product Backlog ordering?
3. How do improvement goals differ from the Sprint Goal?
4. Can actions enter the Sprint Backlog while preserving the Sprint Goal?
5. If an authorization bug strikes mid-Sprint, must it wait for Retro?

**Hint:** pick by risk, Sprint Goal impact, trial cost, reversibility, data, and Scrum accountabilities. Safety bugs require immediate policy response.

### Exercise G — Collaboration and Psychological Safety

A team hides blocked time for fear of bad evaluations. Dashboards show great cycle times while everyone works late resolving dependencies.

1. What are the metric and governance problems here?
2. Is commanding "log blocked time accurately" enough?
3. Which policies and leader behaviors encourage honest data?
4. Which team-health guardrails should be watched?

**Hint:** metrics react to evaluation incentives. You cannot improve with data while people must hide reality; cultivate learning goals, safe escalation, and blameless responses.

### Exercise H — Technical Improvement Without Outcome

A team cuts deploy time from two days to 15 minutes, yet learners still struggle to find lessons and D7 meaningful return stays flat.

1. What did improve?
2. Why can't learning-value improvement be claimed yet?
3. Which product hypotheses should be tested?
4. How does fast Continuous Delivery help test new product hypotheses?

**Hint:** delivery pipelines improved while **the product problem remains unsolved**. Observe user tasks, adjust solutions, ship small slices, and measure outcomes.

## 27. Checklist for Outcome-Based Adjustment

- [ ] Specific **problem** defined by outcomes rather than blaming people.
- [ ] Separated **symptoms, assumed causes, and evidence**.
- [ ] Considered **product value, flow, quality, and sustainability**.
- [ ] Defined WIP, throughput, work item age, and cycle time aligned with workflow.
- [ ] Never used story points, commits, bugs, or Done tickets to rank individuals.
- [ ] Picked a **lever with clear mechanism**: policy, engineering, collaboration, or minimal bundle.
- [ ] New policy specifies **concrete triggers, affected roles, and exceptions**.
- [ ] If using Kanban, Definition of Workflow and WIP control are shared consistently.
- [ ] If using SLE, phrased probabilistically with clear start/finish—never a rigid deadline.
- [ ] If using Scrum, Sprint Goal, Product Goal, decision rights, and Definition of Done stay intact.
- [ ] XP practices chosen to tackle **real technical risks**, not for labels.
- [ ] Product Owner, Developers, and related roles have early business-example alignment paths.
- [ ] Swarming/pairing mechanisms exist when bottlenecks or dependencies arise.
- [ ] Improvement hypothesis defines **trial scope, duration, baseline, metrics, and owner**.
- [ ] **Guardrails** protecting data, privacy, quality, and team health set upfront.
- [ ] **Stop/revert mechanisms** ready if unacceptable risks appear.
- [ ] Before/after evidence uses **identical units, boundaries, and counting rules**.
- [ ] Checked distributions, work mix, seasonality, unexpected events, and alternative causes.
- [ ] Avoided firm causal claims from short-term results alone.
- [ ] Never treated meetings, action counts, or dashboard volume as success metrics.
- [ ] Retrospectives and reviews lead to **clear decisions**, not wishlists.
- [ ] Sprint Review / user feedback genuinely shapes the Product Backlog when warranted.
- [ ] Org-level blockers carry named authorities instead of hiding as "waiting external."
- [ ] Team can explain **what it kept, adjusted, or dropped** based on measured results.
- [ ] Lessons captured lightly in workflows, tests, working agreements, or decision logs.
- [ ] Ready to repeat the learning loop whenever context, product, or capacity shifts.

## 28. Further Reading and Conclusion

- [Agile Manifesto](https://agilemanifesto.org/): values/principles for delivering useful software through collaboration and adaptation.
- [The Scrum Guide](https://scrumguides.org/): Sprint Goal, Product Goal, Definition of Done, Sprint Review, and Sprint Retrospective.
- [The Kanban Guide](https://kanbanguides.org/): Definition of Workflow, WIP control, four flow metrics, and Service Level Expectation.
- Kent Beck and Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004): TDD, CI, refactoring, pairing, small releases, and engineering discipline.
- Mike Rother, *Toyota Kata* (2009): goal-directed improvement habits, grasping current condition, and deliberate experimentation.
- W. Edwards Deming, *Out of the Crisis* (1986): quality systems, management, and learning from process variation.
- Mary and Tom Poppendieck, *Lean Software Development: An Agile Toolkit* (2003): cutting waste, system-wide optimization, and building quality in.
- Gene Kim, Jez Humble, Patrick Debois, and John Willis, *The DevOps Handbook* (2016; updated editions): flow, feedback, and dev–ops learning.
- Jez Humble and David Farley, *Continuous Delivery* (2010): safely delivering changes to production.
- [DORA](https://dora.dev/): research on software delivery capability and stability; useful supplement for measuring technical improvements.

**Conclusion:** Continuous improvement in Agile is not holding more meetings, issuing more rules, or buying shiny tools. It is the capability to **observe real outcomes, select grounded hypotheses, trial fitting policy–engineering–collaboration changes, check effects, and adapt honestly**.

**Policies** ensure work is pulled and finished deliberately; **engineering practices** make software changes fast and safe; **collaboration** brings information and accountability to the right people at the right time. All three must serve **user value, reliable quality, healthy workflow, and sustainable pace**.

**Key takeaway:** An improvement finishes only when the team knows **what changed, what happened afterward, what risks or inference limits remain, and what comes next**. Keep what works, fix what falls short, drop what no longer fits, and keep learning—that is how Agile adapts through early feedback and continuous improvement.
