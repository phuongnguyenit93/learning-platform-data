# Designing an Improvement Experiment with Evidence-Based Verification

A Scrum Team building an online learning platform frequently ends Sprints with multiple Product Backlog Items (PBIs) "coded" yet failing the **Definition of Done (DoD)**. Reviews stretch on, integration tests pile up late in the Sprint, and learners wait longer than expected for **"Continue In-Progress Lesson."** The team proposes limiting **Work in Progress (WIP)** to focus more capacity on finishing started PBIs.

One teammate asks: "Suppose after four weeks Cycle Time drops — how do we know the WIP limit caused it? What if it fell just because tickets were sliced smaller, Sprints had fewer outages, or people skipped tests? And if Cycle Time shrinks yet learners still fail to resume the right lesson, did the improvement really succeed?"

That question sits at the center of this lesson: **designing a verifiable improvement experiment**, rather than trying a new practice and merely feeling things improved.

In adaptive software development, teams constantly generate hypotheses: smaller stories cut rework; frequent integration surfaces bugs earlier; limiting WIP shrinks wait queues; stakeholder Product Backlog reviews prevent building the wrong things. Every hypothesis deserves conversion into **a concrete intervention**, anchored by **baselines, clear metrics, success/risk thresholds**, and empirical validation against real data and user feedback.

This lesson sits in the **Integrated Practice** chapter of **AGILE_DEVELOPMENT**: practicing Agile values and principles via early feedback, incremental delivery, and continuous improvement; weaving user stories, backlogs, Scrum, Kanban, XP, and workflow metrics into context-fit collaboration.

> **Scope note:** Metrics, thresholds, item labels, and scenarios below are **fictional learning examples**, not empirical research findings or universal standards. This guide teaches practical experiment design and evaluation without substituting for formal statistical analysis or mandatory security, testing, and compliance gates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **improvement idea**, a **falsifiable hypothesis**, an **intervention**, and **outcome evidence**.
2. Target a concrete improvement problem tied to the **Product Goal, users, or value delivery stream**.
3. Map causal chains: *intervention → team behavior change → flow/quality signals → product outcome*.
4. Draft an observation-backed **problem statement** without leaping straight from symptoms to methodology buzzwords.
5. Define the **unit of intervention, target population, duration, decision rights, risks, and boundaries**.
6. Compare **before–after, parallel control, staggered rollout, and interrupted time series** designs along with their causal limits.
7. Operationalize **Start, Finish, WIP, Work Item Age, Cycle Time, Throughput, and wait times** consistently without shifting definitions mid-trial.
8. Select one or two **primary metrics**, supporting metrics, **quality/safety guardrails**, and user outcomes.
9. Lock in **keep/adjust/stop thresholds** before peeking at outcomes to avoid moving goalposts afterward.
10. Compute and interpret medians, means, percentiles, percent changes, and throughput on sample datasets.
11. Spot **biases, confounders, sample selection effects, seasonality, survivor bias, and Goodhart's law**.
12. Separate **improved flow metrics** from **product value**, **user fit**, and long-term sustainability.
13. Embed trials cleanly inside **Scrum, Kanban, and XP** without compromising DoD or required compliance.
14. Run mid-trial checkpoints so teams never declare victory from one unusually smooth week.
15. Write an **evidence-based experiment report and next steps**, even when findings turn inconclusive or disprove expectations.

## 2. What Makes an Agile Process Experiment?

### 2.1. Changing Rules Alone Is Not an Experiment

Statements like these express mere **intentions**:

- "Next week we switch to Kanban."
- "Let's double our refinement meetings."
- "Everyone needs to pair program more."
- "Write more unit tests."
- "Cut meeting hours to raise output."

None clarify:

- Which concrete problem is causing harm?
- Why might this shift actually help?
- What observable outcome should shift?
- Which exact unit enters the trial?
- What risks could hurt quality or user value?
- When and how will the team judge whether to continue?

A **verifiable improvement experiment** answers all six — even when practical constraints limit evaluation to a bounded before–after pilot rather than a randomized clinical trial.

### 2.2. Structured Reasoning Loop

```text
Observed problem
    -> Causal mechanism hypothesis
    -> Bounded concrete intervention
    -> Measurable outcome prediction
    -> Consistent baseline & instrumentation
    -> Execution + event/context log
    -> Analyze flow + quality + product outcome
    -> Keep / adjust / stop / iterate
```

**A well-designed experiment can yield "hypothesis not supported."** That is not wasted effort: it prevents scaling a useless or harmful habit organization-wide.

### 2.3. Three Intersecting Experiment Categories

| Type | Core Question | Example |
| --- | --- | --- |
| **System-of-work trial** | Can the team finish quality value faster and more sustainably? | WIP limits, review policies, smaller batch sizes |
| **Engineering trial** | Does a practice cut defects, rework, or change risk? | Contract tests, CI checks, pairing, characterization tests |
| **Product discovery / validation** | Do real learners gain value from this capability? | Prototype Continue Lesson UI, task completion trials |

Throughout our main scenario, **the intervention is a WIP policy**, while learner outcomes track **product-level value**. Flat user outcomes alone don't disprove WIP limits if UX remains flawed; conversely, faster cycle times **never prove product success** by themselves.

## 3. Start with an Observable Problem, Not Framework Labels

### 3.1. Writing a Testable Problem Statement

Example:

> "Over the past four weeks, Standard PBIs in the learner experience stream showed a median Cycle Time near 15.5 calendar days. Many PBIs queued in Review or Verification while Developers kept pulling new Starts. Consequently, Increments finished late and learner feedback dragged. The team wants to test whether capping WIP reduces Start-to-Finish elapsed time without raising regression defects."

Why this works:

- **Scope:** Standard PBIs in the learner stream.
- **Signals:** Elapsed times, wait queues, new-Start behavior.
- **Impact:** Delayed Increments and late feedback.
- **Hypothesis:** Controlling WIP shrinks queues.
- **Guardrail:** Regression defects must not climb.

Never jump straight to **"high WIP is the sole cause"**: scarce reviewers, flaky tests, or oversized PBIs could equally drive delays.

### 3.2. Map Real Workflow Before Intervening

```mermaid
flowchart LR
  I["User need / Product Backlog"] --> R["Ready"]
  R --> D["In Progress"]
  D --> C["Review"]
  C --> T["Verification / Integration"]
  T --> F["Done per DoD"]
  F --> E["Conditional Release"]
  E --> V["Learner feedback"]
  C -. "Waiting for reviewer" .-> C
  T -. "Waiting for CI / env" .-> T
```

Verify whether this mirrors **actual flow**. A single `Review` column frequently masks two distinct waits: automated CI checks and authorized security review. Ground experiments in real queues rather than idealized board templates.

### 3.3. Separate Symptoms from Underlying Mechanisms

| Observation | Candidate Mechanisms | Supporting Evidence Needed |
| --- | --- | --- |
| PBIs drag past Done expectations | Review/CI/batch testing bottleneck | Time-in-state, item age, PR queue logs |
| High concurrent WIP | Starting fresh cards whenever blocked; push intake | Daily Starts, reasons new work opens |
| End-of-Sprint regressions | Late integration, vague DoD | CI failures, API drift, discovery stage |
| Frequent missed Sprint Goals | Overload, incidents, oversized PBIs | Sprint Backlog churn & demand mix |
| Stakeholders rarely see shipped value | Unintegrated Increments or release bottlenecks | DoD fidelity, deployment cadence, Review feedback |

**Never blame one single metric for complex bottlenecks.** Shrinking queues may require WIP caps, yet multi-day mandatory verification demands technical tooling and policy collaboration too.

## 4. Impact Model: Why Should the Change Produce Results?

### 4.1. Sketch a *Predicted* Causal Chain, Not Proven Fact

```mermaid
flowchart TD
  A["Policy: Standard WIP max 5"] --> B["Fewer concurrent open PBIs"]
  B --> C["Focus shifts to finishing Review/Verification cards"]
  C --> D["Less queue waiting & context-switch rework"]
  D --> E["Cycle Time / Work Item Age likely decline"]
  E --> F["Done Increments & feedback arrive earlier"]
  F --> G["Opportunity to lift learner task success"]
  H["CI, DoD, access rules, & tests stay intact"] --> Q["Quality guardrails"]
  C --> Q
  Q --> G
```

Arrows map **predicted causal links (theory of change)** that data must test rather than assume true.

### 4.2. Pick Primary Metrics Close to the Mechanism

Testing WIP limits naturally points first to **Cycle Time, Work Item Age, blocked counts, WIP, and throughput** — signals directly tied to flow mechanics.

Using **multi-month learner course completion** as the sole primary metric lags for months under massive external noise. Keep user outcomes in view as **product-level value metrics or secondary signals**.

### 4.3. Formulate Competing Hypotheses

Alongside "tighter WIP speeds flow," list rival explanations upfront:

- **H1:** Lower WIP genuinely cuts context switching and queue waits.
- **H2:** Reviewer skill bottlenecks dominate, so caps lower visible WIP without speeding Done deliveries.
- **H3:** Slicing smaller or easier PBIs shrunk Cycle Time independently of WIP policy.
- **H4:** Numbers only look cleaner because blocked cards were moved outside Start/Finish bounds.
- **H5:** Cycle Time fell solely by rushing quality and leaking bugs to production.

Competing hypotheses push teams toward **disconfirming evidence**, countering confirmation bias.

## 5. Framing a Falsifiable Hypothesis

### 5.1. Baseline Hypothesis Structure

> **If** [team/unit] applies [measurable intervention] for [duration], **then** [primary metric] will [expected shift vs. baseline], **because** [predicted mechanism], **provided** [guardrails remain intact]. **We will** [data collection & comparison method], and decide **[keep/adjust/stop]** per **[pre-set rules]**.

Concrete instantiation:

> "Across four weeks on Standard PBIs in the learning service, capping active workflow WIP at 5 from Start to Finish (counting blocked cards) and prioritizing finishing older items when full will reduce median Cycle Time by at least 20% versus the four-week baseline. We expect gains from reduced context switching and shorter review waits. Expansion requires holding DoD intact, zero uptick in severe security/quality failures, and comparable data."

**Both 20% and WIP = 5 are illustrative trial thresholds**, not universal Kanban rules.

### 5.2. Hypotheses Must Risk Being Disproven

"We will collaborate better" resists falsification. "Standard PBIs exceeding SLE drop without raising defects" faces clear tests.

Ways our hypothesis can fail:

- Cycle Time scarcely shifts post-trial.
- WIP drops while throughput plunges from scarce reviewers.
- Work Item Age climbs on complex PBIs even as medians dip.
- Quality drops because Done standards eroded.
- Observed weeks coincided with unusually light intake.
- The team ignored pull caps, leaving intervention unexecuted.

### 5.3. Verifiable Still Does Not Guarantee Isolated Causation

Before–after pilots detect **meaningful operational shifts**, yet rarely prove **every ounce of difference stemmed solely from one policy**. Stronger causal attribution demands controlled designs, larger samples, and active confounder tracking.

## 6. Defining Scope and Experimental Units

### 6.1. Unit of Intervention vs. Unit of Analysis

| Concept | Example | Why Keep Distinct |
| --- | --- | --- |
| **Unit of intervention** | One Scrum Team adopting shared WIP policy | Individual cards cannot hold independent WIP rules inside shared queues |
| **Unit of flow measurement** | Standard PBI from Start to Done | Carries timestamps for Cycle Time, Age, and class |
| **Unit of quality measurement** | Product changes shipped in period | Ensures incidents and rework from sibling components aren't missed |
| **Unit of outcome measurement** | Learner session / Continue Lesson task | Learners, not tickets, realize product value |
| **Unit of rollout decision** | Team, product, service, or value stream | Prevents overgeneralizing one team's result company-wide |

Never assume **12 PBIs equal 12 statistically independent observations**: they share reviewers, Sprints, staging environments, and incidents. Because interventions act at the **team-period** level, causal power across just a few weeks remains narrow.

### 6.2. Clear Inclusion Rules

Transparent criteria:

- Include: **Standard PBIs** for the learner stream crossing defined Start and DoD Finish.
- Exclude from main distribution: Urgent security incidents operating under separate triage and SLAs.
- Track separately: Expedites, fixed-date commitments, out-of-scope support, canceled/reopened cards.
- Never hide: Open WIP or blocked cards sitting incomplete at cutoff dates.
- Document: Carry-in items started pre-pilot, Start/Finish rules, rough complexity mix.

Whenever excluding a category from primary averages, keep it **visible in overall workload dashboards**. Never sweep tough items off stats to manufacture clean medians.

### 6.3. Small Pilots That Still Teach Real Lessons

A strong pilot spans:

- One steady team/service.
- Reasonably consistent work types.
- A reversible policy shift.
- Long enough to observe multiple end-to-end completions.
- Lean metrics adequate to inform decisions.

**Never cherry-pick trivial tickets for a pilot and extrapolate to complex enterprise work.**

## 7. Experimental Designs and Their Trade-Offs

### 7.1. Single-Team Before–After

Steps:

1. Measure baseline cleanly pre-change.
2. Publish and execute the new policy consistently.
3. Measure identical bounds post-change.
4. Compare alongside logged concurrent events.

Pros: **fast launch, low operational risk**. Cons: staffing changes, work-mix drift, seasonality, and tooling upgrades confound findings.

Four weeks before vs. four weeks after constitutes a **bounded before–after pilot** — never label it a **randomized controlled trial**.

### 7.2. Parallel Comparison Group

When two comparable teams/streams operate with minimal overlap:

- Team A pilots the policy change.
- Team B retains current workflow over the same window.
- Measure both consistently.
- Compare period shifts accounting for baseline differences.

Pros: helps separate calendar-wide shocks. Cons: teams **rarely match identically** across skill, architecture, and intake; shared reviewers create **spillover**, breaking independence.

Never deliberately withhold **security safeguards or critical fixes** from a "control team" for measurement purity.

### 7.3. Staggered Rollout

Teams adopt sequentially over time:

- Team A starts Week 1.
- Team B starts Week 3 upon readiness.
- Team C adopts once early signals clear.

Allows within-team before–after checks plus staggered cross-team timing comparisons. Still faces confounds if adoption order aligns with readiness, peak seasons, or leadership shifts.

### 7.4. Interrupted Time Series (ITS)

Collects **multiple intervals pre- and post-change**, tracking both level shifts and trend slopes across the policy boundary. Valuable when rich multi-month baseline history already exists.

Limits: upgrading CI, changing headcount, or hitting cohort enrollment peaks right at intervention still muddies attribution.

### 7.5. User-Facing A/B Testing

Fits **product UI/experience changes** when:

- Random assignment rests cleanly at learner/session boundaries.
- Every variant meets full quality and safety gates.
- Zero unauthorized privilege, data, or fairness inequities arise.
- Assignment stays sticky so users don't bounce variants while tracking outcomes cleanly.
- Proper permissions, disclosures/consent where needed, and kill switches exist.

**Never route real learners into insecure variants for an A/B test.** And note: for team WIP rules, user-level randomization measures the **wrong intervention unit**.

### 7.6. Design Comparison Summary

| Design | Ease of Setup | Causal Strength | Key Pitfalls to Guard |
| --- | --- | --- | --- |
| Single-team before–after | High | Limited | Seasonality, work mix, shifting definitions |
| Two-team comparison | Moderate | Stronger if well-matched | Non-equivalent groups, shared bottlenecks |
| Staggered rollout | Moderate | Informative across cohorts | Non-random rollout timing, spillover |
| Interrupted time series | Needs long clean history | Good for level/slope checks | Existing trends, coinciding infra/staff shifts |
| Product A/B test | Infra & ethics dependent | High under proper randomization | Privacy, sample size, interference effects |
| Qualitative case study | Feasible on small teams | Non-causal explanatory insight | Interview bias, subjective interpretation |

**Pick designs fitting context and ethics**, never slapping "A/B test" onto casual comparisons.

## 8. Baselines: Operational Definitions Over Fuzzy Recollection

### 8.1. A Baseline Must Be Audited History, Not Memory

Example:

> "From start of D1 through prior to D29 in the assumed baseline window, 12 Standard PBIs reached DoD-verified Finish, with unedited Start/Finish workflow timestamps. Cycle Time equals calendar days between timestamps. Open WIP items at cutoff stay tracked via Work Item Age and never contaminate Done Cycle Time samples."

Log consistently:

- Exact window and timezone.
- Included and excluded demand classes.
- Distinctions among Start, Finish, Done, and Released.
- Timestamp accuracy and manual status edits.
- Holidays, incidents, or large migrations.
- Handling rules for canceled/reopened cards.
- Open WIP counts and ages at window boundaries.

### 8.2. Qualitative Baseline Context

Never inspect dashboards in isolation:

- Shadow one live PR/PBI review end-to-end.
- Ask Developers why they pull fresh cards when blocked.
- Ask reviewers what missing context slows reviews down.
- Check CI logs and rerun triggers.
- Ask the Product Owner how many finished PBIs delivered visible user impact.
- Inspect learner feedback on finding and resuming lessons.

Qualitative context uncovers **mechanisms invisible in raw timestamps**.

### 8.3. Consistent Definitions Beat Fake Precision

If boards previously marked `Done` on code merge ahead of testing, **fix Finish/DoD definitions** going forward. Yet switching definitions right as the pilot launches breaks **direct before–after comparability**. Instead:

1. Acknowledge legacy data uses incompatible bounds.
2. Backfill historical Done timestamps only where verifiable logs exist.
3. Otherwise gather a fresh clean baseline under true DoD first.
4. Flag any transition break cleanly without claiming invalid comparisons.

## 9. Selecting Primary Metrics, Supporting Signals, and Guardrails

### 9.1. A Dashboard Overflow Is Not an Evaluation Plan

Avoid tracking 40 KPIs just to cherry-pick winners afterward. Structure measures cleanly:

- **Primary metric:** Closest to intervention mechanism — e.g., median Cycle Time of Finished Standard PBIs.
- **Supporting flow metrics:** Average WIP, Work Item Age, throughput, Review wait.
- **Quality guardrails:** Intact DoD, regression bugs, incidents, CI health, security & privacy.
- **Product outcomes:** Task success, resume-lesson completion, real feature usage.
- **Human sustainability:** Interruption rate, overtime trends, cross-team swarming — never individual grading.

### 9.2. Reproducible Metric Definitions

| Metric | Explicit Definition | Watch-Out |
| --- | --- | --- |
| **Median Cycle Time (primary)** | Median calendar days Start → Done for eligible Standard PBIs | Inspect open WIP alongside to curb survivor bias |
| **P85 Cycle Time** | 85th percentile of Finished cards via declared method | Volatile in small sets; cite nearest-rank explicitly |
| **Average WIP** | Daily snapshot average of Started, unfinished Standard PBIs | Keep blocked items counted |
| **Work Item Age** | Elapsed Start-to-now duration for unfinished items | Track max age and full open distribution |
| **Throughput** | Standard PBIs reaching Finish weekly | Maintain uniform slicing; counts ≠ equal value |
| **Review wait** | Elapsed queue duration awaiting review per policy | Requires clean state-entry timestamps |
| **DoD compliance** | Full adherence to shared Done standards | Zero silent waivers mid-trial |
| **Defect escape** | Defects escaping verification into target environments | Account for severity and detection exposure |
| **Task success** | Share of eligible learners completing defined task | Avoid projecting small cohort tests globally |

### 9.3. Guardrails That Trigger Immediate Halts

Examples:

- Discovery of leaked learner progress across accounts → **trigger immediate privacy containment**.
- Skipping required CI/security checks to rush Done → **invalidate affected data points**.
- Rising sustained overtime to uphold low WIP optics → **halt and rebalance capacity/policy**.
- Expanding access/data changes beyond pilot authorization → **freeze unauthorized paths instantly**.

Never wait for "statistical significance" while active harm occurs.

## 10. Designing a Scoped Intervention with Explicit Mechanisms

### 10.1. Trial Policy Design

**Proposed intervention (fictional):**

- **Target stream:** Standard PBIs crossing `In Progress → Review → Verification → Done`.
- **WIP limit:** Cap at **5 concurrent Standard PBIs** Started and unfinished inside workflow bounds.
- **Blocked rule:** Blocked cards stay counted in WIP with owner and unblock reason logged.
- **Pull rule:** Once full, stop pulling Standard starts; swarm on finishing active items.
- **Flow cadence:** Inspect aging cards, queues, and surprises inside existing daily syncs rather than adding extra meetings.
- **Expedites:** Severe security/prod incidents follow authorized runbooks and log disruptions against standard flow.
- **Quality:** DoD, auth checks, CI gates, and release criteria stay unchanged.
- **Duration:** Four-week pilot following four-week baseline, reviewed weekly.
- **Governance:** Team manages operational pull rules; PO guides priority; authorized risk leads steer emergencies.

Note this tests **a coordinated policy bundle** (WIP cap + swarming pull rules), not one isolated lab variable. Report the bundle accurately rather than crediting the number "5" alone.

### 10.2. What Must Stay Stable During the Trial

To interpret WIP policy signals cleanly, keep these reasonably steady during the main window:

- Definition of Done.
- Start/Finish logging rules.
- PBI slicing norms.
- Standard vs. Expedite classification rules.
- Security and review gates.
- Incident/bug logging habits.
- Release rules and overarching goals.

Whenever real security, quality, or product shifts demand changes, **adapt promptly while logging the shift** as a confounder — never let "experiment purity" block urgent fixes.

## 11. Lock Decision Thresholds Ahead of Results

### 11.1. Define "Improvement" Before Viewing Pilot Outcomes

Illustrative policy targets:

| Desired Signal | Pre-Set Decision Threshold | Rationale |
| --- | --- | --- |
| Median Cycle Time | Drop at least **20%** vs. baseline | Operational shift large enough to matter |
| P85 Cycle Time | Hold steady or decline | Prevents sacrificing complex tail items |
| Standard Throughput | No sustained sharp drop once settled | Guards against starving genuine output |
| Average Standard WIP | Converge near **5** per policy | Confirms real policy adherence |
| DoD / CI | Zero relaxed bars or skipped checks | Non-negotiable quality guardrail |
| Severe auth/data defects | Any signal triggers incident/stop response | Zero tolerance trading safety for speed |
| Learner feedback | Track direction without claiming isolated causation | Anchors real user value |

These serve as **practical pilot decision criteria**, not formal statistical alpha thresholds.

### 11.2. Explicit "Keep, Adjust, Stop" Rules

- **Keep for wider evaluation / controlled expansion:** Policy faithfully practiced; aligned multi-metric gains; zero broken guardrails; comparable context.
- **Adjust:** Median drops yet tail ages swell; WIP shrinks while throughput stalls; single-reviewer bottleneck persists; data noisy; rules too rigid.
- **Stop / revert policy:** Guardrail/risk breach, coordination drag outweighs gains, sustained adverse output, corrupted data, or impractical compliance.

Trials **need not force binary "win/loss" labels** on tiny datasets. Concluding "inconclusive — extend with tighter instrumentation" is completely sound.

### 11.3. Name Explicit Decision Authorities

- **Developers & workflow contributors:** Execute pull rules, surface blockers, judge engineering feasibility.
- **Product Owner** (in Scrum): Safeguards product value, Product Backlog order, and Product Goal impact.
- **Scrum Master / flow facilitator:** Fosters transparency, clears systemic friction, protects psychological safety around metrics.
- **Stakeholders / users:** Provide live outcome and risk feedback.
- **Operations / Security / Privacy:** Exercise formal authority over safety and compliance controls.

Never appoint an "experiment czar" empowered to bypass DoD or override product/security owners.

## 12. Data Collection Design and Reliability Checks

### 12.1. Minimal Event Log Schema

```text
work_item_id
type = Standard | Expedite | FixedDate | ...
product_area
started_at (ISO 8601 + timezone)
finished_at (ISO 8601 + timezone; null if open)
current_state
blocked_periods (where measurable)
review_wait_start / review_wait_end (where measurable)
quality_evidence_link
reopened_or_cancelled (status & reason)
notable_context (incident, holiday, version shift)
```

Collect telemetry strictly under **authorized access, privacy, and retention rules**. Omit learner names and PII completely from flow tables.

### 12.2. Calculation Conventions

Assuming timestamps mark **start of relative calendar day Dn**, an item Starting D3 and Finishing D8 gives:

```text
Cycle Time = D8 - D3 = 5 calendar days.

At start of D6:
Since D3 <= D6 < D8, item sits in active WIP.
Work Item Age = D6 - D3 = 3 calendar days.
```

In live systems, compute exact timestamp differences while declaring **timezone and day-conversion rules**. Never tack +1 day onto both endpoints casually when subtracting continuous timestamps.

### 12.3. Prevent Right-Censoring and Survivor Bias

Inspecting purely Done PBIs after four weeks misses complex blocked PBIs still open with **no `finished_at`**. That creates **right-censoring / survivor bias**.

Always report alongside Done sets:

- Open **WIP item count** at period close.
- Open **Work Item Age** distribution, highlighting oldest cards.
- Active blocked counts and elapsed waits.
- Carry-in PBIs started pre-pilot that finished mid-pilot.
- Canceled, split, reopened, or rescoped items.

Never scrub aging WIP items just to make charts look rosy.

### 12.4. Pre-Analysis Data Hygiene Checklist

- Zero Finish timestamps earlier than Start (correct logging errors first).
- Consistent timezones and unit conversions.
- Never double-count reopened cards as fresh completions unless explicitly policy-defined.
- Verify Done status against actual quality evidence links.
- Segregate Expedites/Incidents out of Standard before–after comparisons.
- Reconcile Finished log count against reported throughput.
- Audit WIP snapshots against open-item Start/Finish timestamps.
- Annotate every DoW policy change on timelines.

**Fix broken instrumentation before running fancy analytics.**

## 13. Never Substitute Mechanical Significance Tests for Engineering Judgment

### 13.1. Effect Size vs. p-Values

Seeing median Cycle Time fall from 15.5 to 8.5 days looks operationally striking, yet broader claims must weigh:

- Independent team-periods vs. raw item counts.
- Pre/post work complexity mix.
- Variance and extreme tail outliers.
- Open censored WIP cards.
- Co-occurring incidents, seasonal shifts, and infra changes.
- Data fidelity.
- Which concrete behaviors actually drove shifts.

A **tiny p-value** never proves practical usefulness or rules out confounders; conversely, a large p-value inside tiny samples **never proves zero real effect**.

### 13.2. Never Judge From One Good Day

Right after enforcing WIP limits, four nearly-Done cards might all cross DoD on Day 1. One-day throughput surges **never prove sustained improvement**.

Observe **multiple complete item cycles** spanning newly Started cards as well as carry-ins before drawing conditional calls.

### 13.3. Reject Fake Mathematical Precision

Never claim:

> "WIP limits caused a true 42.81% improvement valid across all engineering teams."

Across 28 total Done cards on one team, speak accurately:

> "In our illustrative pilot, median Cycle Time for finished Standard PBIs dropped ~45%, though sample size and concurrent changes prevent isolating full causality or generalizing automatically to other teams."

## 14. End-to-End Measurement Plan for the LMS Case

### 14.1. Summary Plan Table

| Field | Illustrative Value |
| --- | --- |
| **Problem** | Learner-stream Standard PBIs stall in Review/Verification |
| **Hypothesis** | Capping Standard WIP ≤ 5 and swarming to finish cuts Cycle Time |
| **Intervention unit** | One online-learning product & support team |
| **Baseline** | 4 weeks tracking DoD-anchored Start/Finish bounds |
| **Pilot** | 4 weeks operating under WIP cap policy |
| **Primary metric** | Median Cycle Time of Finished Standard PBIs |
| **Supporting** | P85, Throughput, daily avg WIP, aging WIP, review wait |
| **Quality guardrails** | Unchanged CI/DoD; track regressions, auth flaws, incidents |
| **Product outcome** | "Continue Lesson" task success in eligible learner cohort |
| **Confounders tracked** | Engineering shifts, staffing changes, workload spikes, releases |
| **Checkpoints** | Daily flow check + weekly hygiene audit; final pilot decision |
| **Possible outcomes** | Keep to validate further, adjust limits/rules, or stop |

### 14.2. Pre-Flight Readiness Checklist

- Product Owner and Developers agree on why fixing this stream matters.
- Zero active urgent security bugs being delayed by pilot prep.
- DoD and Finish criteria formally aligned.
- Clean baseline data exists as anchor.
- WIP caps and incident exception rules written plainly.
- Authority covers Review/Verification collaboration, not merely dragging cards.
- Metrics steward enforces zero personal grading.
- Rollback plan ready for **working-policy changes** (distinct from production code rollbacks).

### 14.3. Minimal Experiment Spec Record

```yaml
experiment_id: AGILE-FLOW-01
title: "Cap Standard WIP to shorten PBI completion time"
problem: "Long Review/Verification queues delay usable Increments"
hypothesis: "WIP <= 5 and finish-first pulling cuts median cycle time >= 20%"
scope: "Single team; learner-experience Standard PBIs"
unit_of_intervention: "Team"
baseline: "4 weeks; consistent Start/Finish/DoD definitions"
pilot: "4 weeks; logging incidents and concurrent changes"
primary_metric: "Median Cycle Time of Finished Standard PBIs"
supporting_metrics:
  - "P85 Cycle Time"
  - "Average daily WIP"
  - "Weekly Standard Throughput"
  - "Aging WIP and blocked duration"
quality_guardrails:
  - "Zero relaxation of Definition of Done"
  - "Mandatory CI/security checks remain green"
  - "Halt/escalate immediately on severe data-safety risks"
product_outcome: "Task success: learners resume exact next lesson"
review: "Daily flow sync, weekly data check, end-of-pilot call"
decision_rule: "Keep/adjust/stop using multi-metric evidence & guardrails"
```

This **in-text YAML example** illustrates structured documentation — neither lesson metadata nor a required Scrum/Kanban Guide format. Threshold symbols like `<=` and `>=` sketch criteria requiring explicit timestamps, stewards, and formulas in practice.

## 15. Illustrative Before–After Dataset and Calculations

All figures below are **fictional**. Both baseline and pilot run **four weeks** under uniform rules:

- **Work item:** Small Standard PBI in learner stream passing inclusion criteria.
- **Start:** Timestamp pulled into `In Progress`.
- **Finish:** Timestamp integrated and verified against DoD.
- **Cycle Time:** Calendar days between timestamps.
- **Throughput:** Standard PBIs Finished within four weeks.
- **WIP:** Standard PBIs Started yet unfinished at snapshot time (blocked included).
- **P85:** Nearest-rank percentile, purely illustrating small-sample math.

Notice delivery data stays distinct from production outcomes: this measures **development flow**, not proof of product value alone.

### 15.1. Cycle Times of 12 Finished Baseline PBIs

| Item | Cycle Time (calendar days) | Item | Cycle Time (calendar days) |
| --- | ---: | --- | ---: |
| B01 | 10 | B07 | 16 |
| B02 | 11 | B08 | 17 |
| B03 | 12 | B09 | 18 |
| B04 | 13 | B10 | 19 |
| B05 | 14 | B11 | 21 |
| B06 | 15 | B12 | 24 |

Sorted array:

```text
10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 21, 24

Sum = 10 + 11 + 12 + 13 + 14 + 15
    + 16 + 17 + 18 + 19 + 21 + 24
    = 190 item-days

Finished in 4 weeks = 12 items
Mean Throughput     = 12 / 4 = 3 items/week

Mean Cycle Time     = 190 / 12 = 15.833... days

Median (12 items, ranks 6 & 7) = (15 + 16) / 2
                               = 15.5 days

Nearest-rank P85:
rank = ceil(0.85 × 12) = ceil(10.2) = 11
11th value = 21 days
```

### 15.2. Cycle Times of 16 Finished Pilot PBIs

| Item | Cycle Time (calendar days) | Item | Cycle Time (calendar days) |
| --- | ---: | --- | ---: |
| P01 | 5 | P09 | 9 |
| P02 | 6 | P10 | 9 |
| P03 | 6 | P11 | 10 |
| P04 | 7 | P12 | 10 |
| P05 | 7 | P13 | 11 |
| P06 | 8 | P14 | 12 |
| P07 | 8 | P15 | 13 |
| P08 | 8 | P16 | 15 |

Sorted array:

```text
5, 6, 6, 7, 7, 8, 8, 8, 9, 9, 10, 10, 11, 12, 13, 15

Sum = 5 + 6 + 6 + 7 + 7 + 8 + 8 + 8
    + 9 + 9 + 10 + 10 + 11 + 12 + 13 + 15
    = 144 item-days

Finished in 4 weeks = 16 items
Mean Throughput     = 16 / 4 = 4 items/week

Mean Cycle Time     = 144 / 16 = 9 days

Median (16 items, ranks 8 & 9) = (8 + 9) / 2
                              = 8.5 days

Nearest-rank P85:
rank = ceil(0.85 × 16) = ceil(13.6) = 14
14th value = 12 days
```

### 15.3. Side-by-Side Comparison with Units and Rounding

| Metric | Baseline | Pilot | Observed Shift |
| --- | ---: | ---: | --- |
| Finished items in 4 weeks | 12 | 16 | +4 items |
| Mean weekly throughput | 3 items/wk | 4 items/wk | +1 item/wk (~+33.3%) |
| Mean Cycle Time | 15.83 days | 9.00 days | −6.83 days (~−43.2%) |
| Median Cycle Time (**primary**) | 15.5 days | 8.5 days | −7.0 days (~**−45.2%**) |
| Nearest-rank P85 | 21 days | 12 days | −9 days (~−42.9%) |
| Mean WIP from daily snapshots | ~7 items | ~5 items | −2 items (~−28.6%) |
| Standard PBIs open at period end | Report from logs | Report from logs | **Cannot infer** from Finished table |

Percent-change calculations:

```text
Relative median drop = (15.5 - 8.5) / 15.5
                     = 7 / 15.5
                     = 0.451612...
                     ≈ 45.2%

Relative throughput gain = (4 - 3) / 3
                         = 1/3
                         ≈ 33.3%
```

Mean WIP comes from **separate standardized daily snapshots**, **never derived by averaging the Done array**. Confirming Little's Law requires consistent steady-state series over adequate horizons — **never replace time-averaged WIP with a one-day snapshot or force four-week windows into exact identity**.

### 15.4. Before–After Bar View: Intuitive Yet Easily Misread

```text
Median Cycle Time (calendar days)
Baseline  |###############.  15.5
Pilot     |########.         8.5

P85 Cycle Time (calendar days)
Baseline  |#####################  21
Pilot     |############           12

Throughput (items/week)
Baseline  |###                     3
Pilot     |####                    4
```

This visual shows **fictional summary highlights only** — hiding variance shapes, open WIP cards, and concurrent events.

### 15.5. Key Lesson: Numbers Never Prove Isolated Mechanisms

A 45.2% median drop clears our **pre-set 20% threshold**. Yet we still cannot claim:

> "WIP limits caused the team to speed up by 45.2%."

Why?

- Baseline and pilot sample sizes differ (12 vs. 16).
- Work difficulty and item mix may have shifted.
- Open cards at window end lack Cycle Times.
- Reviewers may have received extra tooling or help.
- Stakeholder shifts, incidents, or holidays varied.
- Four-week windows remain very brief.
- The intervention bundled **WIP cap + swarming pull habits**, impossible to isolate separately.

Sound conclusion:

> "Across this fictional pilot, Finished Standard PBIs showed ~45% lower median Cycle Time, lower P85, and higher throughput. Signals support **continuing the finish-first WIP policy** while enforcing guardrails and tracking open items, yet sparse single-team evidence neither proves sole WIP causality nor justifies blind rollout elsewhere."

## 16. Reading Quality and Product Value Alongside Flow

### 16.1. Supplemental Signals Table

Suppose over the same two windows, the team recorded:

| Illustrative Signal | Baseline | Pilot | Caveat |
| --- | ---: | ---: | --- |
| Median PR review wait | 5 days | 3 days | Verify identical wait timestamp definitions |
| Post-release prod regressions logged | 1 | 1 | Tiny sample; lag may hide late bugs |
| Severe access-control defects | 0 | 0 | Zero found never proves zero latent risk |
| Skipped mandatory DoD / CI steps | 0 | 0 | Audit raw evidence, not just status fields |
| Learners completing "resume exact lesson" | 38/50 | 41/50 | Two tiny cohorts may differ structurally |
| Sampled task success rate | 76% | 82% | +6 percentage points; cannot attribute to WIP |
| Product release milestones | Per approved policy | Per approved policy | Fast Done ≠ fast Released |

**38/50 = 76%; 41/50 = 82%; absolute lift is +6 percentage points**, not a "6% relative boost" (relative lift `(82−76)/76 ≈ 7.9%`, though avoid hyping tiny-sample lifts).

### 16.2. Interpreting Guardrails Honestly

- Zero logged incidents **never proves zero exposure**.
- Equal 1-bug counts across periods **don't prove equal quality** when release counts or exposure times vary.
- Preserving DoD is **necessary**, yet only holds if DoD itself covers real risks.
- Higher task success may reflect cleaner copy, cohort habits, or timing.
- If speed relies on rising overtime, sustainability guardrails fail.

### 16.3. Handling Conflicting Signals

| Outcome Pattern | Rational Decision Path |
| --- | --- |
| Cycle Time drops, severe security flaw hits | Triage incident & evaluate halting intervention; never excuse with flow stats |
| WIP drops, throughput collapses, open ages rise | Cap may be overly tight or bottleneck unaddressed |
| Throughput jumps while DoD weakened | Invalidate improvement claims immediately |
| Median shrinks while P85 & tough card ages swell | Investigate starvation of large/complex work |
| Flow improves while learner task success stays flat | Delivery speed grew, yet product value blockers sit elsewhere |
| Flow unchanged while product quality rises | Valuable quality win despite missing cycle-time prediction |
| Sparse data or sharp work-mix shift | Inconclusive; improve segmentation & baseline before scaling |

**No spreadsheet formula balances lost user data privacy against a few saved Cycle Time days.**

## 17. Variability and Uncertainty in Small Samples

### 17.1. Mean, Median, and Percentiles Answer Different Questions

- **Mean:** Total Cycle Time divided by items; pulled upward heavily by long outliers.
- **Median:** Midpoint of Finished items; resilient against extreme outliers.
- **P85:** Upper tail boundary across sampled Done work via declared rule.
- **Work Item Age:** Live signal for open items — crucial whenever Done medians improve while stalled cards rot silently.

In small sets, **shifting one card swings P85 visibly**. Inspect full sorted arrays or histograms rather than idolizing a single threshold.

### 17.2. Avoid Mechanical Hypothesis Testing

Evaluating team workflow policies requires checking:

- How many **independent teams or periods** exist?
- Autocorrelation across shared team queues.
- Work-mix stability.
- Right-censoring at window boundaries.
- Learning/ramp-up transients early in trials.
- Statistical power for realistic effect sizes.
- Violated independence assumptions in standard t-tests.

Samples of 12 and 16 PBIs across four-week windows **cannot sustain sweeping statistical laws** claiming exact percentage speedups.

### 17.3. Report Uncertainty Transparently

Strong reporting says:

- "Median shifted from 15.5 to 8.5 days in this sample."
- "Comparison is single-team before–after lacking an independent control."
- "Open WIP cards lack final Cycle Times."
- "We cannot rule out concurrent confounders."
- "We propose extending one more cycle while segmenting by PBI type."

**Methodological honesty strengthens credibility**, rather than weakening genuine operational wins.

## 18. Designing Against Common Measurement Biases

### 18.1. Selection Bias: Shifting Work Mix

If baseline held complex PBIs while pilot held tiny bug fixes, Cycle Time plunges even under zero workflow improvement.

Fictional illustration:

| Period | Simple Items | Complex Items | Constant Type Duration |
| --- | ---: | ---: | --- |
| Baseline | 2 | 8 | Simple = 4d, Complex = 12d |
| Pilot | 8 | 2 | Simple = 4d, Complex = 12d |

Combined median collapses **from 12 days to 4 days**, yet **zero improvement occurred inside either item type**.

This **Simpson's-style mix/aggregation trap** requires:

- Segmenting items cleanly by type/complexity/risk.
- Publishing pre/post mix shares explicitly.
- Never cherry-picking easy cards for pilot demos.
- Comparing matched classes or adjusting analyses clearly.

### 18.2. History / Seasonality Shocks

- Baseline hit semester kickoff with heavy support traffic.
- Pilot landed during quiet holidays.
- Major DB migrations or partner API changes occurred mid-window.
- Key reviewer went on leave in baseline and returned during pilot.
- Infra upgrades stabilized staging mid-trial.

You cannot erase real-world history — **log dates, scope, and plausible magnitude** so teams interpret trends accurately.

### 18.3. Regression to the Mean

Launching an intervention right after **your worst Sprint all year** guarantees natural bounce-back even from a placebo change. Examine **multi-period baselines and trends** whenever possible.

### 18.4. Survivorship / Right-Censoring Bias

Measuring only Done cards silently ignores:

- Oversized PBIs still crawling forward.
- PBIs stalled in security or migration waits.
- Cards bounced back during QA.
- Abandoned cards that burned weeks before cancellation.
- Reset or reassigned cards.

Remedy: publish **open WIP cohorts**, live ages, state histories, and cohort survival tracking for all cards Started inside the pilot window.

### 18.5. Measurement / Gaming Bias

Whenever bonuses tie to shrinking medians, people instinctively:

- Redefine Start to "when coding starts" instead of intake pull.
- Flip status Done ahead of full testing.
- Split tightly coupled PBIs into artificial micro-cards.
- Shove blocked cards back into Backlog.
- Cherry-pick trivial tickets.
- Log filler maintenance tickets to boost throughput.

Counter this through **explicit definitions, log audits, quality guardrails, and zero personal metric punishments**. Guard against **Goodhart's Law**: once a metric turns into a high-stakes target, it stops measuring the underlying truth.

### 18.6. Hawthorne / Observation Effects

Knowing an experiment is underway often nudges teammates to update boards cleanly and review PRs faster regardless of the exact WIP cap. That alertness still helps, yet **distinguish transparency habits from the specific limit parameter**.

### 18.7. Contamination / Spillover

If Pilot Team A shares a reviewer with Control Team B, Team A's WIP cuts may **free up reviewer time for Team B**, blurring Team B as a pure control.

Map **shared dependencies and bottlenecks** before launching multi-team controls.

### 18.8. Multiple Comparisons / Cherry-Picking Winners

Measuring 25 KPIs and spotlighting only the three that turned green biases conclusions badly. Lock in **primary metrics and guardrails upfront**, disclose contradictory signals, and tag post-hoc findings honestly as **exploratory**.

## 19. Protecting Quality and Learners Throughout Every Trial

### 19.1. User Safety Is a Constraint, Never a Trade-Off Variable

Internal process trials must never relax:

- Account and course-level access controls.
- Personal data privacy safeguards.
- Required tests and code reviews.
- Legal, security, or contractual mandates.
- Incident response and release governance.
- Scrum's Definition of Done.
- Reasonable rest and fair staffing policies.

If security reviews choke flow, experiment with **earlier shift-left reviews, automated checks, or cross-trained authorized backups** — never silently drop security gates.

### 19.2. Safety Overrides Experimental Cleanliness

If mid-pilot an API flaw leaks Learner A's progress to Learner B, never delay patching just "to keep pilot numbers clean." Instead:

1. Trigger authorized incident response immediately.
2. Contain exposure within policy.
3. Log the disruption transparently in pilot notes.
4. Assess whether the workflow hypothesis stays testable.
5. Adjust bounds or stop the pilot if warranted.

**Ethics and user protection always outrank tidy before–after graphs.**

### 19.3. Keep Learner PII Out of Experiment Spreadsheets

Measure task success using **aggregated counts or authorized pseudonymous IDs** rather than raw names, emails, or personal study logs. Enforce:

- Least-privilege access and retention limits.
- Zero PII inside study guides or broad team boards.
- Proper permissions and notices where required.
- No speculative profiling on sampled cohorts.
- Safe user feedback/opt-out channels.

### 19.4. UX Pilots Never Excuse Unverified Security Risks

If an A/B branch fails authorization verification, **never expose even 1% of live learners**. Gradual rollouts limit unknown risk *after* mandatory safety bars pass — never as substitutes for testing.

## 20. Running Experiments Inside Scrum

### 20.1. Scrum Already Provides Inspect–Adapt Scaffolding

A Scrum Team can run structured improvements across Sprints while preserving:

- Product Goal guiding product value.
- Effectively ordered Product Backlog.
- Sprint Goal focusing each Sprint.
- Self-managing Developers owning Sprint execution.
- Uncompromised DoD and usable Increments.
- Sprint Review inspecting Increment & value with stakeholders.
- Sprint Retrospective improving quality and team effectiveness.

**Not every Sprint demands formal lab rituals.** Yet for meaningful policy changes, explicit hypotheses and checks dramatically boost learning.

### 20.2. Turning Retrospectives into Testable Hypotheses

Sample Retrospective framing:

> "We noticed ~60% of active PBIs idling in Review mid-Sprint. Hypothesis: high Standard WIP pushes us to start new cards instead of finishing items stuck in Review. For the next two Sprints, let's test capping WIP at 5 and checking aging WIP daily to swarm finishes. We'll track median Cycle Time, aging outliers, and regression bugs."

Note 60% is merely **an illustrative trigger** — measure real snapshots before adopting.

### 20.3. Daily Scrum Stays Focused on the Sprint Goal

During Daily Scrum, Developers ask:

- Which open items need review/testing to hit our Sprint Goal?
- Did anything breach WIP limits, and why?
- Which blocked PBI warrants pairing or swarming today?
- What DoD evidence remains unverified?
- Do we need PO scope adjustments in the Sprint Backlog?
- Is our trial policy putting the Sprint Goal at risk?

Daily Scrum **must never turn into experiment reporting for managers**, nor replace its core purpose.

### 20.4. Sprint Review and the Product Backlog

Stakeholders want **working Increments and product value updates**, not just Cycle Time histograms. The PO adjusts the Product Backlog whenever learner feedback shifts value priorities.

A WIP trial speeds execution yet **never decides product priorities for the PO**.

### 20.5. Never Force Trials to Equal One Single Sprint Arbitrarily

If Sprints run two weeks while baselines/pilots require four weeks each, track **two Sprints per phase**. Avoid pronouncing final verdicts off the last afternoon of Sprint 1 alone.

Each Sprint continues shipping DoD Increments cleanly; **process evaluation spans its own appropriate measurement window**.

## 21. Running Experiments Inside Kanban

### 21.1. Definition of Workflow Grounds Comparability

Explicitly define your **Definition of Workflow (DoW)** across the pilot scope:

- Included work item classes.
- Exact Start and Finish triggers.
- Observable active and queue states.
- WIP control rules.
- Pull, blocked, and expedite rules.
- Reference Service Level Expectation (SLE).

Without locked Start/Finish rules, before–after Cycle Time comparisons fall apart.

### 21.2. WIP Limits Mean Real Behavioral Change, Not Sticky Labels

Real execution requires:

1. Publishing limits visibly.
2. Swarming to **finish old cards** whenever full.
3. Keeping blocked items counted inside WIP.
4. Shifting build engineers to help Review/Verification rather than starting extras.
5. Defining strict expedite emergency rules.
6. Treating limit breaches transparently as learning prompts, not hidden shame.
7. Tuning limits empirically after adequate windows.

**If people keep pulling new tickets regardless**, the "WIP trial" never actually ran.

### 21.3. Using SLEs to Manage Aging Ahead of Finish

Given a tentative reference SLE like "85% of Standard PBIs finish in ≤ 12 calendar days," inspect items hitting 10–12 days **while still open**, not post-mortem at month end.

SLEs state **probabilistic expectations**, never rigid guarantees. Avoid promising "100% finish under 12 days" off thin samples.

### 21.4. Combining Quality Guardrails with Board Signals

Make quality queues visible directly on the board:

- PBIs awaiting authorization checks.
- PBIs blocked on LMS API contracts.
- PRs awaiting authorized reviewers.
- Done PBIs queued awaiting release windows.
- Pre-prod regressions caught during verification.

Keep **development WIP separate from release queues**; shrinking coding waits helps learners little if Done code sits weeks awaiting deployment windows.

## 22. Running Engineering Experiments with XP

### 22.1. TDD and Contract Tests

Hypothesis:

> "Adding automated contract tests across the Progress API–LMS boundary will expose schema drift earlier and cut end-of-Sprint integration rework."

Trial setup:

- Target one high-churn endpoint contract.
- Include positive, negative, auth, and stale-data scenarios.
- Wire checks directly into CI.
- Log detection stage and rework hours.
- Track escaped bugs and CI runtime overhead.
- Avoid refactoring every contract blindly at once.

**Higher test counts never automatically equal better quality**; measure caught failure modes and safe changeability.

### 22.2. Pair Programming / Swarming

Hypothesis:

> "Pairing our domain expert with a teammate on tricky `ProgressPort` PBIs will shrink review waits and single-person bottlenecks while holding quality steady."

Track:

- Review wait by item type.
- Cycle Time and Work Item Age.
- Number of teammates able to safely edit/debug the module.
- Regression and incident rates.
- Coordination drag and teammate feedback.

Never frame pairing as "two devs on one card cuts speed 50%." **The unit of value is finished, defect-free delivery.**

### 22.3. Refactoring

Hypothesis:

> "Adding seams and characterization tests around legacy batch modules before new features will cut contract rework and subsequent review waits."

Refactoring carries **lagged payoffs**. One week rarely captures full ROI. Watch **churn hotspots, integration bugs, onboarding/review speed**, while avoiding "lines refactored" as a vanity target.

### 22.4. Continuous Integration

Hypothesis:

> "Integrating small batches daily with automated boundary verification will surface integration defects earlier instead of bunching up late in Sprints."

Track:

- Commit-to-CI feedback duration.
- Build/test failure causes and rates.
- Late-stage integration defects.
- Review/merge wait times.
- Escaped bugs and release stability.

**CI never mandates continuous unapproved production deploys.** Even environments tied to monthly release windows gain huge reliability from frequent automated integration testing.

## 23. Experiments Around Backlog Clarity and Value Discovery

### 23.1. Vertical Slicing Shifts

Hypothesis:

> "Refining PBIs into vertical user-behavior slices with crisp Done criteria will cut requirement rework and Start-to-Done durations."

Watch:

- Time spent awaiting AC clarification.
- Reopens from misunderstood specs.
- Cycle Time and open item age.
- Share of Sprint PBIs reaching DoD.
- Usable Increment readiness.
- Learner usability checks.

**Never slice horizontally into separate UI/Backend/QA tickets and boast each cleared Done.**

### 23.2. Backlog Refinement Tweaks

Example:

- Run 10–15 minute edge-case Gherkin chats with PO, Dev, and testing lens before pulling key PBIs.
- Spot permission/data hazards upfront.
- Tag uncertain assumptions openly.
- Pull truly Ready slices instead of starting blindly and stalling.

Measure **requirement rework, spec-blocked hours, open age, and user feedback**. If extra prep meetings starve flow instead of helping, streamline prep quickly.

### 23.3. Product Discovery ≠ Delivery Optimization

Teams can enjoy **blazing Cycle Times** building features learners ignore. Shift hypotheses into **product discovery**, e.g.:

> "Placing the Resume button directly inside the learner's active course header lifts successful lesson-resume task completion."

Validate via usability prototypes, pilot flags, or ethical A/B trials rather than counting Done tickets.

## 24. Illustrative Week-by-Week Execution Roadmap

This roadmap tracks a **four-week baseline plus four-week pilot** — adapt durations freely to your context rather than treating eight weeks as mandatory.

### 24.1. Baseline Weeks B1–B4

| Week | Key Focus | Evidence Produced |
| --- | --- | --- |
| **B1** | Align DoW/DoD, product bounds, intake rules, key risks | Data dictionary, product scope brief |
| **B2** | Audit timestamps & blocker reasons against real PBIs | Clean WIP snapshots, trustworthy Cycle Times |
| **B3** | Shadow Review/Verification, interview devs & stakeholders | Queue maps, competing hypotheses |
| **B4** | Lock hypothesis, policy spec, guardrails, decision rules | Signed experiment charter & clean baseline |

Keep fixing **urgent bugs and security risks** throughout baseline — never leave users hurting just to look bad pre-trial.

### 24.2. Pilot Weeks P1–P4

| Week | Activity | Watch Closely |
| --- | --- | --- |
| **P1** | Launch WIP ≤ 5 policy, pull rules, incident logs | Is policy genuinely understood and followed? |
| **P2** | Track aging & blockers daily; finish before starting; log exceptions | How do WIP and queue waits shift? |
| **P3** | Audit risks, stalled tough items, external events | Any unintended side effects or gaming? |
| **P4** | Freeze dataset under pre-set rules; inspect jointly | Keep / adjust / stop call & next hypothesis |

**Never shift WIP limits mid-trial (5 → 4 → 6) and report the messy stretch as one unified condition.** Whenever policies change mid-way, mark phase breaks explicitly.

### 24.3. Check-In Cadence

- **Daily:** Open WIP, aging items, blockers; mitigate safety risks immediately.
- **Weekly:** Data hygiene, throughput, aged tails, incidents, policy adherence.
- **Sprint / Product Review:** Done Increments, learner outcomes, Product Goal progress.
- **Retrospective:** Behavioral friction and unexpected side effects.
- **Pilot Close:** Evaluate against pre-locked thresholds while stating limitations openly.

## 25. Making Calls When Positive Signals Remain Uncertain

### 25.1. Multi-Dimensional Decision Matrix

| Signal Pattern | Interpretation | Example Decision |
| --- | --- | --- |
| Median drops > 20% | Encouraging near-mechanism movement | Check guardrails & mix next |
| P85 and open ages hold/drop | Complex tail cards aren't silently rotting | Safe to monitor further |
| Real WIP falls without hiding blocks | True behavioral compliance | Grounds to keep trial running |
| Throughput holds with quality intact | No immediate output drag visible | Consider cautious continuation |
| Zero severe security defects logged | Guardrails held in tested window | Does not guarantee zero latent bugs |
| Work mix / seasons shifted sharply | Weak causal attribution | Extend baseline/segment cleanly |
| Fatigue & overtime climb | Unsustainable workload | Tune limits, review staffing & scope |
| Learner outcomes stay ambiguous | Delivery improved; value unproven | Launch product discovery experiment |

### 25.2. Concluding on Our Sample Dataset

A balanced decision reads:

> "Cycle Time, P85, WIP, and throughput moved favorably in our sample with zero observed guardrail breaches. Given single-team scope and short windows, we **do not claim the 45% drop came solely from WIP limits**. We will extend the policy one more four-week cycle with stricter item-type segmentation and open-WIP tracking before considering broader rollout."

### 25.3. Outcome Gains vs. Capability Learning Gains

Even when medians refuse to budge, trials frequently yield:

- Cleaner workflow timestamps.
- Exposed hidden bottlenecks.
- Crisper incident triage channels.
- Grounded forecasting baselines.
- Unified understanding of DoD and Release gates.

Those represent **authentic learning wins** — just report them honestly as operational learning rather than falsely claiming your primary speed hypothesis passed.

## 26. Anatomy of a Complete One-Page Experiment Report

### 26.1. Required Sections

A concise practical brief covers:

1. **Problem & strategic priority.**
2. **Falsifiable hypothesis & predicted causal mechanism.**
3. **Concrete intervention, scope, and timeline.**
4. **Comparison design & measurement boundaries.**
5. **Pre-locked baseline, primary metric, and guardrails.**
6. **Full observed results including unfinished WIP.**
7. **External confounders & data quality caveats.**
8. **Careful interpretation & uncertainty limits.**
9. **Keep/adjust/stop call with clear rationale.**
10. **Named steward, next review date, and follow-up trial.**

### 26.2. Sample Concise Report

```text
EXPERIMENT: AGILE-FLOW-01
Question: Does capping Standard WIP cut PBI completion time?
Unit: 1 team, 1 learner-experience stream
Design: Before–after, 4-week baseline + 4-week pilot
Intervention: Standard WIP <= 5, finish-first pulling; separate urgent incident lane
Boundaries: Start = In Progress, Finish = DoD verified
Primary threshold: Median Standard Cycle Time drops >= 20%
Guardrails: Unchanged DoD/CI; security & severe defects
Fictional observations:
  Baseline: 12 Done, median 15.5d, P85 21d, throughput 3/wk
  Pilot:    16 Done, median 8.5d, P85 12d, throughput 4/wk
  Avg daily WIP snapshot: ~7 -> ~5
  Task success (small cohort): 76% -> 82%
  Prod regressions: 1 -> 1; zero security incidents logged
Limitations: Single team, short duration; work mix, open ages, &
             parallel changes leave causality unisolated
Interpretation: Positive flow signals without absolute causal proof
Decision: Keep policy 4 more weeks; audit work mix & track open WIP
Ownership: Team + Product Owner; security checks under policy authority
```

Whenever forms include a `decision` tag, favor **"Continue validating"** over premature "Complete success" while sample uncertainty stays high.

## 27. Reusable Experiment Canvas

### 27.1. Design Prompts

| Field | Core Question |
| --- | --- |
| **Title / ID** | Unique identifier distinguishing this trial from parallel changes? |
| **Problem** | Which user/flow harm occurs, backed by what proof? |
| **Goal** | Linked Product Goal, Sprint Goal, or service target? |
| **Hypothesis** | Changing X drives Y via mechanism Z? |
| **Competing hypotheses** | What else could produce identical numbers? |
| **Intervention** | Exact behavioral/technical rule shifts? |
| **Experimental unit** | Team, workflow stream, feature, or user cohort? |
| **Inclusion / exclusions** | Which cards/users enter or sit out, and why? |
| **Comparison design** | Before–after, control, staggered, or other? |
| **Baseline** | Measurement window, source, Start/Finish triggers? |
| **Primary metric** | Single decisive mechanism-linked metric? |
| **Supporting metrics** | Diagnostics explaining mechanism shifts? |
| **Guardrails** | Non-negotiables & immediate stop triggers? |
| **Outcome** | Concrete user/business value signal & denominator? |
| **Limits / biases** | Seasonality, work mix, sample size, dependencies, spillover? |
| **Duration** | Start/end dates spanning adequate completion cycles? |
| **Governance / authority** | Who runs the change, who owns risk/release sign-off? |
| **Decision rules** | Exact thresholds triggering keep/adjust/stop/extend? |
| **Communication** | Who receives updates & when expectations refresh? |
| **Next learning step** | Follow-up experiment whether supported or refuted? |

### 27.2. Fill-in-the-Blank Hypothesis Card

```text
ID: ___________________________
Observed problem: _____________
Team / scope: _________________
Linked Product Goal: __________
Assumed root cause: ___________
Concrete intervention: ________
Predicted mechanism: __________
Primary metric: _______________
Baseline / range: _____________
Pre-set improvement target: ___
Guardrails & stop triggers: ___
Concurrent shifts: ____________
Data sources / hygiene: _______
Decision date: ________________
Call + evidence: ______________
Next learning cycle: __________
```

### 27.3. Pre-Launch Canvas Sanity Check

- Can two teammates execute the intervention **consistently**?
- Can we audit whether the intervention **actually ran**?
- Does the primary metric sit close enough to the causal mechanism?
- Do guardrails block pushing risk onto users?
- Do baseline and pilot enforce identical bounds?
- Are open unfinished items explicitly tracked?
- Are stop triggers and decision authorities clear?
- Can the team safely conclude **"inconclusive"** without personal blame?

## 28. Eight More Improvement Trial Blueprints

### 28.1. Upgrading Product Backlog Refinement

**Hypothesis:** Aligning business examples ahead of Start lowers requirement blockers and rework loops.

**Intervention:** Brief 10–15 min edge-case huddles (PO/Dev/test view) ahead of pulling complex Standard PBIs — never bloating every simple card into long meetings.

**Signals:** Spec-blocked time, misunderstood reopens, Cycle Time, task outcomes.

**Guardrails:** Prevent bloated prep overhead; keep DoD fixed.

**Limit:** Easier PBIs alone can cut rework regardless of refinement habits.

### 28.2. Cross-Team Contract Testing

**Hypothesis:** Automated consumer–provider contract tests on Progress APIs catch schema drift pre-merge.

**Intervention:** Wire contract suite on one churn-heavy endpoint into CI.

**Signals:** Pre-merge contract catches, late integration bugs, fix latency, pipeline health.

**Guardrails:** Maintain full auth/data suites; keep critical E2E intact.

**Limit:** More pre-merge catches signal **stronger detection**, not deteriorating code quality.

### 28.3. Shrinking PR Sizes

**Hypothesis:** Smaller, context-rich PRs reduce review queues and revision loops.

**Intervention:** Coach vertical sliceability with PR context/test links; preserve reviewer permissions.

**Signals:** Review waits, bounce counts, CI health, Cycle Time, regressions.

**Guardrails:** Never break builds into non-integrable fragments or skip tests.

**Limit:** Tiny PRs touching sensitive auth still merit thorough review.

### 28.4. Targeted Pairing on Siloed Modules

**Hypothesis:** Deliberate pairing slashes single-reviewer waits and boosts LMS incident coverage.

**Intervention:** Pair expert and learner on selected `ProgressPort` PBIs with documented tests/notes.

**Signals:** Cards stalled on one reviewer, teammates able to explain/patch safely, regressions, completion duration.

**Guardrails:** Never bypass access controls; avoid overtime burnout.

**Limit:** Knowledge transfer payoffs often take several weeks to surface.

### 28.5. Reducing Release Batch Sizes

**Hypothesis:** Preparing smaller independently verified release candidates trims crunch near fixed release windows.

**Intervention:** Separate compatible independent changes with clean versioning and rehearsal checklists.

**Signals:** Late pre-release defects, release prep hours, rollbacks/incidents, release queue age.

**Guardrails:** Honor change windows, formal approvals, and migration safety.

**Limit:** Release cadence itself may stay monthly while stability and trust jump.

### 28.6. Unifying Shared Product DoD

**Hypothesis:** One shared DoD across multi-team Scrum eliminates "our team finished yet integration fails."

**Intervention:** Co-define integration/test thresholds across teams and surface evidence early.

**Signals:** PBI reopens, late integration defects, item ages, usable Increment frequency.

**Guardrails:** Never dilute DoD for comfort; protect data controls.

**Limit:** Tightening DoD initially **raises reported Cycle Times** cleanly because Finish reflects true completion — never compare directly against legacy "code-done" clocks.

### 28.7. Cross-Functional Feature Collaboration Over Layer Handoffs

**Hypothesis:** Cross-functional slicing eliminates sequential UI/API/QA handoff waits.

**Intervention:** Pilot a slice cohort where UI, backend, and test collaborate simultaneously through Done.

**Signals:** Handoff counts, blocked hours, end-to-end Cycle Time, DoD pass rate, task success.

**Guardrails:** Support security and ops boundaries cleanly without expecting instant polymaths.

**Limit:** Deep organizational shifts take longer horizons and disciplined comparisons.

### 28.8. Distributed Async Code Reviews

**Hypothesis:** Structured PR context, dependencies, and async handoffs trim timezone review ping-pong.

**Intervention:** Standardize PR templates, overlap windows, and authorized backup reviewers.

**Signals:** Review wait hours, clarification rounds, age, team sentiment.

**Guardrails:** Respect off-hours rest; never leak secrets/PII into public chats.

**Limit:** Holidays and seasonal clock shifts affect timing spreads.

## 29. Interpreting Unexpected or Adverse Results

### 29.1. Policy Executed Yet Cycle Time Refused to Drop

Likely explanations:

- WIP limit didn't truly alter daily pull behavior.
- An external team bottleneck stayed untouched.
- PBIs remained oversized and poorly sliced.
- Authorized reviewers/testers stayed swamped.
- Flaky CI/environments stalled finishing.
- Pre-pilot aged WIP skewed completions.
- Trial window too short for steady flow.

**Never declare "Kanban/WIP limits don't work"** off one pilot; isolate the missing link and revise hypotheses.

### 29.2. Cycle Time Dropped Yet Throughput Dropped Too

Possible causes:

- Overly tight WIP caps idled teammates whenever external waits hit.
- Higher quality verification required legitimate test depth.
- Harder work types entered the stream.
- Staffing dipped or major incidents pulled focus.
- Small sample volatility swung weekly counts.

Inspect **WIP, open ages, quality, and item mix** jointly rather than isolating two headline counts.

### 29.3. Flow Sped Up While User Outcomes Stayed Flat

Critical diagnostic prompts:

- Are we solving **a real learner need**?
- Did Finished Increments actually **release to learners**?
- Is the UI discoverable and intuitive?
- Is cohort traffic large enough to detect movement?
- Do learner outcomes lag past trial duration?
- Do LMS permissions or data gaps block impact?
- Can rapid prototypes or usability tests accelerate product learning?

**Delivery efficiency ≠ product effectiveness.** Never flog teams for higher throughput when the core need remains misunderstood.

### 29.4. Guardrails Broke

Whenever permission flaws rise or DoD cracks:

1. Prioritize **user protection / incident response** immediately.
2. Halt or roll back the contributing workflow change within authority.
3. Log findings and artifacts securely.
4. Refuse marking incomplete work Done.
5. Diagnose systemic policy gaps.
6. Resume only once verified protections hold.

## 30. Experiment Design Anti-Patterns

| Mistake | Why It Weakens Findings or Causes Harm | Remedy |
| --- | --- | --- |
| Pick a framework first, hunt justifying data | Confirmation bias | Start from problems & rival hypotheses |
| Skip baselines altogether | Impossible to judge shift magnitude | Audit starting state with explicit caveats |
| Bundle five shifts, credit just one | Confounds causal mechanisms | Isolate changes or report as package |
| Leave Start/Finish fuzzy | Cycle Time loses meaning | Lock DoW/DoD bounds & timestamps |
| Analyze Completed cards alone | Hides stalled aging work | Report open Work Item Age & end WIP |
| Strip blocked cards from WIP | Fabricates low WIP | Retain WIP history with blocker logs |
| Shift DoD mid-trial yet compare raw | Broken Finish boundaries | Re-baseline or break timeline cleanly |
| Feed pilot trivial tasks | Selection bias | Set strict inclusion rules, disclose mix |
| Baseline off one terrible Sprint | Regression to the mean | Inspect multi-period historical trends |
| Spotlight only pretty KPIs | Selective reporting | Lock primary + guardrails upfront; share all |
| Label before–after an "A/B RCT" | Overstates causal certainty | Declare exact design & limitations |
| Ignore severe defects to finish pilot cleanly | Sacrifices users for metrics | Halt / mitigate safety immediately |
| "p < 0.05 means business success" | Confuses stats with product value | Inspect effect size, outcomes, guardrails |
| Ignore PBI sizing & work-type shifts | Breaks period comparability | Segment types & report mix openly |
| Turn individual throughput into bonuses | Breeds metric gaming | Keep flow metrics strictly team/system-level |
| Equate more unit tests with fewer bugs | Counts effort over detection | Track escaped bugs & risk coverage |
| Omit trial length & stop rules | Encourages goalpost moving | Set duration, checkpoints, stop triggers |
| Force "success" to protect sponsors | Kills organizational honesty | Welcome falsified trials cleanly |
| Roll out globally from one team pilot | Ignores context/risk variance | Re-pilot selectively with transfer checks |
| Drop Product Goals to obsess over flow | Ships useless work faster | Anchor trials to user value outcomes |
| Confuse Done with live Released | Users wait unseen | Track dev flow and release gates distinctly |
| Bypass safety bars for Cycle Time wins | Drives live defects & rework | Protect DoD, CI, security, verification |
| Omit seasonal spikes or outages from logs | Distorts attributions | Keep annotated context logs |
| Move success thresholds post-hoc silently | Hindsight bias | Label new ideas strictly exploratory |

## 31. Comprehensive Practice Exercises

Exercises below reuse our fictional dataset unless noted otherwise. Focus on **experimental reasoning and evidence literacy**, beyond pure arithmetic.

### Exercise 1 — Ideas vs. Falsifiable Hypotheses

Four raw proposals:

1. "Add an extra weekly refinement meeting."
2. "Cap Standard WIP at 5."
3. "Switch everything to Kanban for speed."
4. "Add contract tests on Progress APIs."

For each, specify:

- Observed problem prompting the proposal.
- Falsifiable hypothesis.
- Predicted causal mechanism.
- One primary metric.
- Non-negotiable guardrail.
- Evidence pattern refuting the hypothesis.

### Exercise 2 — Fixing an Evidence-Free Problem Statement

A manager declares:

> "Developers are sluggish lately. Let's lift throughput by mandating everyone keep two active tickets at all times."

Rewrite into a neutral, testable problem statement including:

- Minimal diagnostic evidence required first.
- Start/Finish definitions.
- Affected users or value stream.
- Unverified causal hypotheses.
- Criteria deciding whether tightening vs. raising WIP merits testing.

### Exercise 3 — Picking the Right Evaluation Design

Evaluate three scenarios:

- **A:** Single Scrum Team, no parallel team, two months of clean flow history.
- **B:** Two similar-service teams sharing code reviewers yet separate backlogs.
- **C:** One learner course screen testing two "Continue" button placements, both passing auth and policy review.

Recommend **before–after, time series, conditional comparison, or A/B** for each, detailing key biases — especially shared-reviewer **spillover**.

### Exercise 4 — Primary Metric Movement

From Section 15's Cycle Time arrays:

1. Sum baseline and pilot Cycle Times.
2. Compute pre/post means.
3. Compute pre/post medians.
4. Compute absolute median shift.
5. Compute relative percentage reduction.
6. Did results clear the pre-set 20% threshold?
7. Why does clearing 20% **still fail to prove isolated causation**?

### Exercise 5 — Percentiles and Long Tails

Using Section 15's sorted arrays:

1. Compute nearest-rank P85 for 12 and 16 items.
2. Cite exact item ranks used.
3. If an open pilot item sits unfinished at age 27 days, why might Completed P85 still look sleek?
4. Which metrics capture that stalled item cleanly?
5. When tools use interpolated percentiles instead, what must reports declare?

### Exercise 6 — Throughput and WIP Conservation

Baseline logged 12 Finished items in 4 weeks; pilot logged 16 in 4 weeks; average daily WIP snapshots hovered near 7 and 5.

Tasks:

- Compute average weekly throughput pre/post.
- Compute percentage throughput gain.
- Compute percentage WIP drop.
- Explain why single end-of-week snapshots cannot substitute for daily average WIP.
- List **at least three gaming tricks** that shrink reported WIP without improving real flow.

### Exercise 7 — Little's Law Claims in Trial Reports

Someone writes:

> "At WIP 7 and throughput 3/week, Cycle Time equals exactly 7/3 weeks — so we can guarantee every PBI finishes in that exact time."

Tasks:

1. Compute `7/3` weeks converted to 7-day calendar days.
2. Compare against Section 15's baseline mean Cycle Time.
3. Explain why exact matches aren't required inside four-week windows.
4. State Little's Law's validity prerequisites.
5. Rewrite the takeaway accurately without promising fixed card deadlines.

### Exercise 8 — How Selection Bias Manufactures Fake Median Gains

From Section 18.1:

- Baseline: two easy **4-day** items + eight hard **12-day** items.
- Pilot: eight easy **4-day** items + two hard **12-day** items.

Compute both medians, explain why overall gains prove illusory, and propose **stratified analysis and sampling safeguards**.

### Exercise 9 — Contradictory Guardrail Signals

Pilot metrics show:

- Median Cycle Time: 15d → 9d.
- Throughput: 3 → 4 items/week.
- Three PBIs reopened over skipped mandatory tests.
- One severe production authorization flaw surfaced.
- Expedites were scrubbed from flow datasets.

Decide whether to claim "success," list immediate user-protection actions, and specify required data re-audits.

### Exercise 10 — Running a Flow Trial Inside Scrum

A two-week Scrum Team with clear Product Goal and Done Increments wants to test WIP limits to stop end-of-Sprint review pileups.

Plan out:

- Preserved Scrum accountabilities and events.
- Aligning Sprint Goals with the trial.
- Tracking aging WIP inside Daily Scrum.
- Choosing at most one compatible engineering tweak without ruining attribution.
- Protecting DoD.
- Roles of Sprint Review and Retrospective.
- Final post-pilot decision authority.

### Exercise 11 — Kanban WIP and SLE Pilot

A software maintenance group handles Standard bugs, fixed-date compliance tasks, and live critical incidents.

Draft a Definition of Workflow specifying:

- Work classes and Start/Finish bounds.
- Real observable states.
- WIP caps and blocked policy.
- Grounded SLE phrasing with percentile, duration, units, and source.
- Expedite/incident authority rules.
- User-safety protection rule.
- Compliance audit check confirming real policy adherence.

### Exercise 12 — Scoped XP Trial

Contract bugs repeatedly break between Progress APIs and the LMS. The team proposes simultaneously adopting full TDD, writing 200 new integration tests, mandatory pairing, and trunk-based branching.

Design **a smaller, falsifiable starter experiment** specifying primary metric, quality guardrails, duration, and confound logging.

### Exercise 13 — User-Facing A/B Outcome Trial

The PO wants to test two placements for the Continue button to help learners resume lessons faster.

Design:

1. Clear task-success definition and denominator.
2. Cohort scope and clean randomization mechanics.
3. Ensuring both variants uphold permissions and DoD.
4. Primary outcome plus safety guardrails.
5. Learning effects, cross-device users, and return-visit caveats.
6. Halt triggers and honest sample-limit disclosure.

### Exercise 14 — Valuable Learning From Negative Results

Post-pilot, median Cycle Time stayed flat, yet logs uncovered a 6-day median wait in `Review` driven by one sole authorized reviewer.

Specify:

- Which hypothesis lacked support?
- What vital new insight emerged?
- What logical next experiment follows?
- Which security/approval boundaries must stay protected?
- Why calling the initial pilot a "speed win" would mislead?

### Exercise 15 — Multi-Team Shared Environment Trial

Three Scrum Teams on one product share one Product Backlog and DoD. Team A pilots WIP limits while sharing one E2E staging env and one security reviewer with Teams B and C.

Evaluate:

- **Units of intervention vs. measurement**.
- Spillover / contamination risks.
- Why Team A gains wouldn't directly generalize to B and C.
- Designing a clean **staggered rollout**.
- Architectural or cross-skilling investments cutting shared queues.
- Keeping an Integrated Increment and shared DoD intact.

### Exercise 16 — Monthly Production Release Gates

A legacy platform reaches DoD regularly yet deploys strictly inside monthly production change windows.

Separate instrumentation for:

- Development Cycle Time.
- Release queue age.
- Integration and migration defects.
- Total lead time to users.
- Post-release product outcomes.

Explain why **bypassing change approvals or misusing feature flags as workarounds** violates safety goals.

### Exercise 17 — Drafting a One-Page Brief

Using Sections 15–16 data, write a complete brief covering problem, hypothesis, intervention, unit, baseline/pilot metrics, math, guardrails, outcomes, limitations, keep/adjust/stop call, next trial, owner, and review date — honoring methodological humility.

### Exercise 18 — Full Experiment Canvas Presentation

Pick an authentic team pain point:

- PBIs blocked over fuzzy acceptance criteria.
- Chronic Review waits in one service.
- Flaky CI inflating Verification queues.
- Recurring post-release hotfixes.
- Horizontal UI/backend/QA tickets missing user value.

Populate Section 27's **Experiment Canvas** for a 5–10 minute walkthrough verifying: "If data contradicts our pet theory, will we honestly revise or drop it?"

## 32. Reference Solutions and Self-Verification Guide

### 32.1. Numerical Answers for Section 15

| Measure | Baseline | Pilot |
| --- | ---: | ---: |
| Finished Standard PBIs | **12** | **16** |
| Sum of Cycle Times | **190 item-days** | **144 item-days** |
| Mean Cycle Time | **15.83 days** | **9.00 days** |
| Median Cycle Time | **15.5 days** | **8.5 days** |
| Nearest-rank P85 | **21 days** | **12 days** |
| Four-week Throughput | **12 items** | **16 items** |
| Mean Weekly Throughput | **3 items/wk** | **4 items/wk** |
| Mean Daily WIP Snapshot (assumed) | **7 items** | **5 items** |
| Sampled Learner Task Success | **38/50 = 76%** | **41/50 = 82%** |

- Median drop: `(15.5 − 8.5) / 15.5 ≈ 45.2%`.
- Throughput lift: `(4 − 3) / 3 ≈ 33.3%`.
- Mean WIP drop: `(7 − 5) / 7 ≈ 28.6%`.
- Mean Cycle Time drop: `(15.833 − 9) / 15.833 ≈ 43.2%`.
- Baseline P85: `ceil(0.85 × 12) = 11` → 11th item = **21 days**.
- Pilot P85: `ceil(0.85 × 16) = 14` → 14th item = **12 days**.
- Task success lifted **6 percentage points**; **cannot be attributed causally to WIP caps**.

### 32.2. Little's Law Check

```text
Assumed Baseline:
Average WIP ≈ 7
Average throughput ≈ 3 items/week

Implied Average Cycle Time under steady-state bounds:
7 / 3 = 2.333... weeks
      ≈ 16.33 calendar days (7-day weeks)

Assumed Pilot:
Average WIP ≈ 5
Average throughput ≈ 4 items/week

5 / 4 = 1.25 weeks
      = 8.75 calendar days
```

Observed Finished sample means (**15.83** and **9.00 days**) land close yet never match 16.33 and 8.75 identically. **Do not "fudge numbers to match"**: daily WIP snapshots are rounded, periods are short, items cross boundary edges, and workflows fluctuate. Rigorous Little's Law validation demands long, clean, boundary-aligned stationary traces.

### 32.3. Selection Bias Solution

- Baseline: two 4-day items + eight 12-day items → median **12 days**.
- Pilot: eight 4-day items + two 12-day items → median **4 days**.
- Within-class durations stayed **4 days** and **12 days** — **zero intra-class improvement**.
- Global median fell strictly from shifting easier ticket shares, not faster work.

Report **work mix, class shares, and stratified distributions**, alongside open WIP ages and operational shocks.

### 32.4. Broken Guardrail Decision

Never claim "success" alongside an active production authorization breach. Contain **user exposure via incident response immediately**, audit bypassed DoD tests, reintegrate hidden expedites into workload visibility, and halt/fix any contributing workflow rule. **Never barter user data privacy for faster Cycle Times.**

### 32.5. Experiment Canvas Self-Review Rubric

Rate each row **0–2 points** purely for design feedback (not an official Agile certification exam):

| Criterion | 0 pts | 1 pt | 2 pts |
| --- | --- | --- | --- |
| **Problem & value** | Names framework only | Problem stated without user impact | Evidenced problem linked to user outcomes |
| **Hypothesis** | Unfalsifiable slogan | Prediction remains vague | Clear intervention, mechanism, metrics, conditions |
| **Baseline & hygiene** | Absent | Numbers lack clear definitions | Explicit bounds, cohorts, sources, limits |
| **Comparison design** | Unspecified | Before–after ignoring bias | Well-matched design flagging biases & mitigations |
| **Guardrails** | Absent | Generic safety talk | Concrete quality/security bars & stop triggers |
| **Decision call** | Binary "good/bad" | Mentions checking later | Clear keep/adjust/stop rules, owners, review dates |
| **Honesty & learning** | Hunts only confirming data | Mentions caveats lightly | Discloses adverse data, confounders, next experiments |

Max illustrative score: **14**. Focus solely on **sharpening experimental rigor**, never chasing points.

## 33. Pre-, Mid-, and Post-Trial Checklists

### 33.1. Before Launch

- [ ] Problem grounded in evidence and tied to learner/system value.
- [ ] Symptoms clearly separated from hypothesized mechanisms.
- [ ] Falsifiable hypothesis documented upfront.
- [ ] Intervention specified crisply enough for consistent execution.
- [ ] Units of intervention and measurement kept distinct.
- [ ] Linked Product Goal, service target, or risk clear.
- [ ] Scope inclusion/exclusion rules explicit.
- [ ] Ethical, feasible comparison design picked.
- [ ] Baseline captures window, bounds, sources, and reliability notes.
- [ ] Primary and supporting metrics locked upfront.
- [ ] DoD, security, privacy, ops, and risk guardrails protected.
- [ ] Keep/adjust/stop thresholds and decision owners named.
- [ ] Checkpoints, metrics steward, and stakeholder brief cadence set.
- [ ] Zero unapproved user risk introduced in the name of testing.

### 33.2. During Execution

- [ ] Policy executed faithfully rather than sitting unread on wikis.
- [ ] Every Started, unfinished work item stays counted in WIP.
- [ ] Blockers and aging work remain visible and actively relieved.
- [ ] Start/Finish bounds, DoD, and counting units stay steady.
- [ ] Incidents, staffing/CI/release changes, and shocks logged cleanly.
- [ ] Required quality/security gates keep passing green.
- [ ] Learners and stakeholders maintain working feedback channels.
- [ ] Zero metric-based personal grading or penalties.
- [ ] Rapid halt path triggers immediately if guardrails break.
- [ ] Success targets never shifted silently after viewing numbers.
- [ ] Teammates feel safe surfacing rival hypotheses.
- [ ] Sustainable pace preserved without chronic overtime.

### 33.3. During Analysis

- [ ] Sample sizes and exact periods reported for both windows.
- [ ] Means, medians, and percentiles note formulas cleanly.
- [ ] Unfinished Work Item Age and end-of-period WIP disclosed.
- [ ] Throughput and WIP respect consistent DoW bounds.
- [ ] Work mix, sizing, and complexity shifts examined.
- [ ] Seasonality, staffing, CI updates, and co-interventions logged.
- [ ] Flow shifts clearly separated from user outcomes.
- [ ] Full guardrail data published without cherry-picking.
- [ ] Refuses declaring absolute isolated causation from simple before–after data.
- [ ] Avoids equating "zero bugs logged" with "zero latent risk."
- [ ] Sample limits and external validity boundaries stated openly.
- [ ] Post-hoc slices marked clearly as exploratory.

### 33.4. After Decisions

- [ ] Keep/adjust/stop/extend decision carries rationale and owner.
- [ ] Retained policies codified in team agreements / DoW cleanly.
- [ ] Disproven hypotheses captured as valuable team lessons.
- [ ] Pilot expansion bounded explicitly by safety conditions.
- [ ] Ongoing tracking continues past a single rosy week.
- [ ] Concrete backlog items or actions follow new discoveries.
- [ ] Sensitive study records handled per data policy.
- [ ] Re-evaluation trigger set for shifting skills, demand, or architecture.

## 34. Twelve Principles for Credible Improvement Experiments

1. **Start from user pain or systemic flow problems**, never tool enthusiasm.
2. **Trace the mechanism:** articulate *why* shifting habits yields results.
3. **Ensure falsifiability:** if every outcome counts as victory, you aren't experimenting.
4. **Cleanly defined baselines** beat precision to four decimal places.
5. **Lock primary metrics upfront**; pair flow, quality, outcome, and sustainability signals.
6. **Protect non-negotiable guardrails:** never trade DoD, authorization, data safety, or obligations.
7. **Never hide unfinished WIP:** open aging cards prove current wait friction.
8. **Separate correlation from causation:** disclose designs and confounders candidly.
9. **Celebrate negative results honestly:** catching flawed policies early saves huge waste.
10. **Decide contextually:** keeping, tuning, stopping, or gathering more data can all win.
11. **Prefer small, reversible, observable trials**, especially around legacy and gated systems.
12. **Blend Scrum, Kanban, and XP around real needs** without turning rituals into idols.

## 35. Summary

**Designing verifiable improvement experiments** marks a hallmark of mature Agile engineering. Rather than tossing out vague wishes to "work differently," teams learn to **pinpoint real problems, craft falsifiable hypotheses, pick targeted interventions, lock baselines, measure within strict boundaries, uphold safety guardrails, and decide judiciously**.

In our running LMS case, **capping Standard WIP and pulling finish-first** coincided with encouraging fictional flow signals: median Cycle Time falling from **15.5 to 8.5 days**, throughput rising from **3 to 4 items/week**, and average WIP dropping roughly **7 to 5 items**. Yet a brief before–after comparison **never proves isolated causation** — interpret alongside work mix, open unfinished WIP, parallel incidents, team feedback, and learner outcomes.

**Scrum** establishes goals, Increments, and inspect–adapt rhythm; **Kanban** equips flow visibility through WIP, Work Item Age, Cycle Time, and SLEs; **XP** cuts rework via TDD, CI, pairing, and refactoring. Improvement experiments blend these pragmatically while never eroding **Definition of Done, data protection, or legitimate decision authority**.

The endgame is never producing slick executive slide decks — it is **learning early, eliminating evidenced waste, preserving rock-solid quality, and steadily lifting sustainable user value**.

**Carry these questions into every experiment:**

> **"What did we predict? What did we actually observe? What else could explain the shift? Are users and quality truly better off? And what should we test next?"**

## References

1. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — early feedback, working software, and continuous adaptation.
2. [The Scrum Guide](https://scrumguides.org/scrum-guide.html), November 2020 edition — empiricism, Scrum events, Product Goal, Sprint Goal, Increment, and Definition of Done.
3. [The Kanban Guide](https://kanbanguides.org/english/) — Definition of Workflow, Work in Progress, Work Item Age, Throughput, Cycle Time, and Service Level Expectation.
4. [Scrum.org — Kanban Guide for Scrum Teams](https://www.scrum.org/resources/kanban-guide-scrum-teams) — layering flow practices seamlessly onto Scrum.
5. Kent Beck & Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004) — TDD, pairing, CI, refactoring, and fast technical feedback.
6. Daniel S. Vacanti, *Actionable Agile Metrics for Predictability: An Introduction* (2015) — flow measurement, distributions, aging WIP, CFDs, and forecasting.
7. John D. C. Little, "A Proof for the Queuing Formula: L = λW", *Operations Research* 9(3), 1961 — Little's Law linking average WIP, throughput, and Cycle Time under stationary bounds.
8. Donald G. Reinertsen, *The Principles of Product Development Flow: Second Generation Lean Product Development* (2009) — variability, queues, WIP, batch size, and flow economics.
9. Ron Kohavi, Diane Tang & Ya Xu, *Trustworthy Online Controlled Experiments: A Practical Guide to A/B Testing* (2020) — rigorous design, telemetry, and pitfalls in online controlled experiments.
10. William R. Shadish, Thomas D. Cook & Donald T. Campbell, *Experimental and Quasi-Experimental Designs for Generalized Causal Inference* (2002) — causal inference frameworks and validity threats.
11. Eric Ries, *The Lean Startup* (2011) — build–measure–learn loops and validated product hypotheses.
12. Alistair Croll & Benjamin Yoskovitz, *Lean Analytics* (2013) — actionable metric selection anchored in real learning.
13. Nicole Forsgren, Jez Humble & Gene Kim, *Accelerate: The Science of Lean Software and DevOps* (2018) — software delivery performance alongside quality and organizational health.
14. [DORA — DevOps Research and Assessment](https://dora.dev/) — empirical research on delivery reliability and continuous improvement.
15. [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration and rapid automated feedback.
16. [NIST — Secure Software Development Framework](https://csrc.nist.gov/Projects/ssdf) — secure development practices guiding risk-appropriate guardrails.
