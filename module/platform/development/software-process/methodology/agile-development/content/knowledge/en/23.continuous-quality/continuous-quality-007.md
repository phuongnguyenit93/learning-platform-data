# Preventing End-of-Cycle Defect and Verification Pileups

A Scrum Team runs two-week Sprints. During the first eight days, the board fills with "coding done" cards; on day nine, testers receive a huge batch to verify. Business bugs, authorization bugs, and integration errors start surfacing. Developers juggle fixing old bugs, supporting testing, and preparing Sprint Review. Several cards get marked Done because "only testing remains", yet no genuinely usable Increment exists to deliver to users.

This is a form of **end-of-cycle quality pileup**. The team appears fast early in the cycle yet pays heavy costs in waiting, context switching, investigation, and rework at the end. When defects surface late, original context has faded, code has changed repeatedly, and one bug can ripple across multiple items.

**Continuous quality** does not mean zero bugs, testing everything instantaneously, or forcing every member to master every tool. It means **building quality into every slice of work**, pulling feedback closer to where changes happen, making unverified work transparent, and improving the system so defects never accumulate into an unmanageable queue.

This lesson belongs to the **Continuous Quality** chapter of **AGILE_DEVELOPMENT**. Agile principles—early feedback, incremental Increment delivery, continuous improvement—connect directly with **user stories, Product Backlog, Scrum, Kanban, XP, risk-based testing, and flow metrics**. The focus is concrete action so **Sprint end, timebox end, or pre-release never turns into "bug-fixing season."**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize signs of **defects, testing, and integration piling up at cycle end**.
2. Distinguish **code complete**, **verified**, and **Done** under completion standards.
3. Design user-story slices carrying acceptance criteria, testing, and integration from the start.
4. Select early feedback loops: business clarification, reviews, automated checks, CI, and specialist checks.
5. Use WIP, work item age, cycle time, wait times, and open-defect counts to spot pileup risks.
6. Organize bug fixing, testing, and rework within realistic capacity instead of dumping everything on a QA role.
7. Apply triage policies, Definition of Done, release quality, and authorized incident response.
8. Design a one-to-two-Sprint improvement experiment and evaluate outcomes with data rather than gut feelings.

## 2. What Is an End-of-Cycle Quality Pileup?

A common yet risky workflow:

~~~mermaid
flowchart LR
    A["Analyze many requirements"] --> B["Code a large batch"]
    B --> C["Push to QA at Sprint end"]
    C --> D["Find many bugs"]
    D --> E["Rush fixes + retest"]
    E --> F["Wait for integration/release"]
    D -.->|"Bugs bounce back"| B
~~~

In this flow, **verification work does not disappear**; it merely gets pushed to a later moment and another capability group. When it lands, the system can receive work faster than it can process it, forming queues.

### 2.1. Four Common Pileup Forms

| Pileup Type | Symptom | Consequence |
|---|---|---|
| **Unclarified requirements** | Stories enter Sprint with vague key acceptance criteria | Developers guess; misunderstandings surface at acceptance |
| **Delayed testing and reviews** | Many "Dev Done" cards, few meeting Done criteria | Verification queues grow, cycle time stretches |
| **Late bugs and rework surge** | New bug counts spike near delivery; older bugs stay unresolved | Context switching, eroded forecast reliability |
| **Deferred integration & operations** | Running against real DB, API, release environments only at Sprint end | Dependencies, config, data, or permission bugs appear too late |

**Having bugs does not mean the process failed.** Catching bugs early while testing a new hypothesis can be healthy. The problem is **hidden defects, long repair queues, or late discovery leaving the team too little time and context to react safely**.

### 2.2. Quality Pileup Differs From Final Control Gates

A product may require legal, security, or release approvals before production. Those steps can be legitimate governance controls.

The **mistake** is using that final step as the **first time** the team checks core behaviors, access control, or data consistency. Continuous quality aims to **verify early whatever can be verified early**, while preserving specialized reviews when needed.

## 3. Why Do Bugs and Verification Pile Up at the End?

### 3.1. Optimizing Local Steps Instead of Value Flow

A team might measure "how many stories Developers finished coding" and treat moving a card to QA as done. If QA receives work faster than verification capacity, **user wait time never shrinks**, even when Dev Done counts look high.

For example:

- Development sends an average of **8 stories/week** to awaiting verification.
- Verification and fixing capacity actually finishes **5 stories/week** to Done criteria.
- Under steady conditions, the queue before Done grows by roughly **3 stories every week**.

Numbers here are an illustrative model: item sizes, rework, and capacity vary. Yet it shows **pushing more work into a bottleneck never increases whole-system throughput**.

### 3.2. Oversized Stories Lacking Vertical Slices

A story like "Build entire workshop management" spanning UI, API, database, email, cancellations, and reports delays meaningful end-to-end testing for days. By the time anyone tries it, piles of assumptions are baked into code.

Splitting into technical layers—**"build API", "build UI", "build database"**—can assign tasks, yet rarely yields usable software to verify with users.

### 3.3. Treating Quality as Solely QA's Job

Developers finish coding and "hand over to QA to own quality"; QA joins only after features are built. This causes two problems:

1. Critical business questions arrive too late.
2. Test setup and environments turn into **serial dependencies**.

**Dedicated testers add immense value**, yet should never be the lone "owners of quality." Building quality software requires **jointly planning, building, reviewing, testing, and fixing**.

### 3.4. Rewarding Starting Over Finishing

When performance tracks tasks started, lines of code, or stories "Dev Done", teams open more work instead of helping older items reach Done. **Rising WIP** stretches wait times and erases shared context.

### 3.5. Slow or Unreliable Feedback Tools

Once-daily CI, ignored flaky tests, broken staging environments, or irreproducible test data push Developers to postpone verification. Bugs stay hidden until one giant test sweep.

### 3.6. No Policy for Open Defects

Bugs sit in the backlog for weeks lacking severity, owners, or review dates. Near deadlines, every bug suddenly becomes "urgent" and derails plans.

## 4. Shifting From "End-of-Cycle Inspection" to "Built-In Quality"

A healthier flow:

~~~mermaid
flowchart TD
    A["Pick small value slice"] --> B["Clarify examples and risks together"]
    B --> C["Write fitting tests/checks, prep data/environment"]
    C --> D["Develop + review + integrate early"]
    D --> E["Verify per slice"]
    E --> F{"Meets Done standards?"}
    F -->|"No"| G["Fix immediately while context is fresh"]
    G --> D
    F -->|"Yes"| H["Complete Increment"]
    H --> I["User/operations feedback"]
    I --> A
~~~

**Continuous quality does not force rigid waterfall micro-steps**; in practice, clarification, coding, testing, and review overlap and loop. What must hold is **each slice is verified before declaring completion**.

### 4.1. Changing the Management Questions

| Questions Driving End-of-Cycle Pileups | Questions Oriented Around Value Flow |
|---|---|
| How many stories finished coding today? | How many stories **reached Done** and are ready to deliver value? |
| How much work does QA have left; when can QA go faster? | Where are verification waits forming, and how can the team help? |
| How can we start three more stories? | Which items are closest to Done that the whole team can finish together? |
| Can we skip a few tests to hold the date? | Can we **trim optional scope** while keeping quality standards intact? |
| How many bugs were closed? | Were critical risks resolved, verified, and prevented from recurring? |
| Can Sprint Review demo this feature? | Does this Increment meet DoD and can we present status truthfully? |

## 5. Definition of Done Protects Outcome Honesty

In **Scrum**, **Definition of Done (DoD)** is the commitment bound to the Increment describing the required quality state. A PBI **cannot count as part of an Increment** unless it meets DoD. DoD must comply with organizational standards if present; otherwise, the Scrum Team creates a product-appropriate DoD.

**"Code complete" is not a synonym for Done.** Merged code lacking required authorization tests or mandatory integration remains unfinished work.

### 5.1. Illustrative DoD for Workshop Registration

| Condition | Expected Evidence |
|---|---|
| Business rules clarified | Acceptance examples for eligibility, capacity, duplicates, errors |
| Code integrated | Build and mandatory checks pass on exact changes |
| Core behavior verified | Risk-aligned unit, service, or integration tests |
| Data consistency intact | Concurrency and integrity checks on fitting mechanisms |
| Access permissions right | No unauthorized reading/editing of another's registration |
| Clear user feedback | Success/failure outcomes show trustworthy states |
| No blocking quality issues | Related bugs/risks fixed or handled per policy |
| Minimum operability ready | Fitting logs, alerts, failure handling, and needed docs |

This is an example only, not a mandatory DoD for all organizations. **Do not mechanically stuff every PBI detail into DoD**: DoD sets shared Increment standards, while acceptance criteria clarify PBI-specific behavior. Both complement each other.

### 5.2. Never Rewrite DoD to "Save" Delivery Day

Suppose the last-seat registration item failed concurrency testing. Never rewrite Done rules to "coded + unit tested" right before Sprint Review just to boost completion stats.

The team can **negotiate deferring an optional feature**, alter technical design, or update forecasts, yet **never mask unmet quality**. When standards genuinely need updating, base changes on risk and proper agreement—not metric tricks.

## 6. Clarify Requirements and Verification Before Coding Starts

Many late-Sprint bugs stem from **early requirements misunderstandings**. Prevention requires more than extra post-coding tests—it requires **bringing business, development, and testing perspectives together early**.

### 6.1. Three-Perspective Example

**User story:** As a learner, I want to register for an open workshop to reserve a valid seat.

| Perspective | Early Questions to Clarify |
|---|---|
| **Business / Product Owner** | Who is eligible? Is there a deadline? When is a registration confirmed? |
| **Developers** | How does the database handle last-seat contention? Is the API idempotent? What dependencies exist? |
| **Testing / Quality** | Concurrent requests, duplicates, network failures, reading others' data, deadline-edge cancellations? |

A brief conversation delivers more value than dozens of test cases written **after** a flawed solution is already built.

### 6.2. Verifiable Acceptance Criteria Example

~~~gherkin
Feature: Workshop registration

  Scenario: Register when seats are available
    Given learner A is eligible to join W
    And W has one available seat
    When A registers for W
    Then A receives an accurate confirmed status
    And confirmed seats do not exceed capacity

  Scenario: Two learners compete for the last seat
    Given W has only one seat remaining
    When A and B submit registration requests near-simultaneously
    Then at most one new registration is confirmed
    And each request receives a clear outcome

  Scenario: Protect personal data
    Given A is registered for W
    When B lacks permission to view A's registration
    Then the system denies access
~~~

Gherkin here is a **behavior description**, not an executable test suite without step definitions, test data, and tool configuration.

### 6.3. Do Not Over-Specify the Distant Future

Early clarification does not mean detailing the entire Product Backlog upfront. Prioritize **near-term PBIs**, major dependencies, and critical risks. Distant, shifting items refine as new evidence arrives.

## 7. Slicing PBIs for Within-Cycle Verification

An oversized PBI bundling many behaviors delays meaningful testing until everything is done. **Slicing into valuable vertical slices** enables earlier review and testing.

### 7.1. Workshop Slicing Examples

| Oversized PBI | More Useful Slices |
|---|---|
| "Complete workshop system" | Browse open workshops; register one valid seat; view my registrations; cancel per policy; reminders |
| "Build account module" | Secure login for one role; view own data; update permitted profile fields |
| "Integrate external service" | Verify API contract; complete one happy flow; handle key errors and safe retries |

Every slice needs **complete behavior, integration, and risk-fitting verification**. Never call "UI finished" an Increment if users cannot complete a useful action and the product fails DoD.

### 7.2. Real Slicing vs. Fake Slicing

**Real slice:** "Learner views own registrations" delivers independent end-to-end behavior passing tests and quality checks.

**Fake slice:** "Write controller", "create entity", "build repository" are technical tasks needing assembly before yielding usable results.

Technical tasks can live inside a Sprint Backlog, yet when tracking **Done stories** or value throughput, keep counting policies clear.

### 7.3. Prioritize "Finishing Over Starting"

When a PBI finishes coding and waits for verification, the team should ask whether they can **finish it together** before pulling new PBIs. Smaller batch sizes cut review waits, catch bugs sooner, and keep context fresh.

## 8. Integrating Testing Throughout Each PBI

Instead of sequential "BA writes → Dev codes → QA tests", activities overlap cleanly:

1. **Pre-implementation:** Clarify behavior, assumptions, risks, data, and test criteria.
2. **At kickoff:** Build fitting tests or prep verification; check dependencies early.
3. **During implementation:** Unit tests, reviews, pairing, continuous integration, layered probes.
4. **Upon slice assembly:** Verify end-to-end behavior; fix issues while context is fresh.
5. **Before Done:** Check DoD, open issues, check reliability, and operational readiness.
6. **Post-delivery:** Gather real feedback, track escaped defects, feed lessons back into backlog.

### 8.1. "Shift Left" and "Shift Right" Complement Each Other

**Shift left** moves learning and issue detection earlier: clarifying rules, threat modeling, tests, and reviews right alongside code creation.

**Shift right** keeps verifying under live usage: monitoring, controlled experiments, user feedback, alerts, and incident analysis.

**Never misread shift right as permission to skip pre-release tests**. Known high risks must be mitigated before exposing users to harm. Post-delivery observation **adds evidence and catches unforeseen edge cases**, never replacing mandatory checks.

## 9. Multi-Tier, Risk-Based Test Strategy

No single unit/integration/E2E ratio fits all teams. Pick layers by **defect type, feedback speed, reliability, and maintenance cost**.

| Layer or Method | What Does It Verify? | Workshop Example | Limitation |
|---|---|---|---|
| **Unit test** | Small logic with clear inputs/outputs | Is learner eligible to register? | Mocks do not prove real DB works |
| **Service/component test** | One component's internal cooperation | Service returns fitting status | Can miss external boundary flaws |
| **Integration test** | Data, transactions, real APIs | Concurrent last-seat requests yield one booking | More complex environment setup |
| **Contract test** | Services agree on interface format | Notification API receives expected payload | Does not replace full flow checks |
| **End-to-end test** | Real user journey | Log in → browse → register → view status | Slower, environment-sensitive |
| **Security test** | Permissions, data, config at boundaries | B cannot read A's registration | No suite catches every vulnerability |
| **Performance/load test** | Can system handle target traffic? | Peak registration opening rush | Needs representative workload |
| **Exploratory testing** | Surprises via purposeful probing | UI glitches, rare sequences | Needs note-taking; cannot fully automate |
| **Accessibility/usability** | Can diverse users operate cleanly? | Clear error messages, keyboard navigation | Usually needs automated + human checks |

### 9.1. Catch Bugs at the Right Layer

If the bug is an **eligibility rule**, unit tests spot it instantly. If it is a **concurrent transaction**, test at the real database boundary. If it is **schema mismatch**, contract tests plus a real integration run catch it.

**Adding more tests of one type helps nothing if that layer is blind to the failing risk.**

### 9.2. Never Turn E2E Into the Entire Test Strategy

A giant nightly E2E suite catches bugs late, obscures root causes, and stalls on environments. Keep key E2E journeys while **pushing faster, steadier checks down to fitting layers**.

## 10. XP Practices That Reduce Bugs and Rework

Engineering disciplines from **Extreme Programming** directly fuel continuous quality.

### 10.1. TDD: Feedback While Changes Are Small

The **Red – Green – Refactor** loop:

1. **Red:** Write one small test for desired behavior; verify it fails for the right reason.
2. **Green:** Write minimal code to pass.
3. **Refactor:** Improve internal design while tests guard behavior.

TDD catches drift early and lowers fear of refactoring, yet **unit TDD never replaces integration or risk-based security verification**.

### 10.2. Pair Programming and Early Reviews

Two people tackling high-risk areas like viewing permissions or last-seat locking can:

- Expose hidden assumptions immediately.
- Spot design flaws before huge PRs form.
- Share knowledge, reducing single-reviewer bottlenecks.
- Write meaningful tests with instant feedback.

Pairing need not happen 100% of the time; apply per **goal, complexity, skill, and team agreement**.

### 10.3. Continuous Integration

**CI** steers teams to integrate small changes frequently and **act on build/test results**. A pipeline running only Friday night cannot prevent integration bugs from Monday.

Essentials:

- Build and test on the **exact commit** under review.
- Mandatory verification steps display clear pass/fail outcomes.
- Keep changes small so failures isolate quickly.
- Broken shared branches get prompt attention.
- Failure reports give enough detail to reproduce without exposing secrets.
- Broader suites run on fitting schedules without being forgotten.

### 10.4. Frequent Refactoring

**Refactoring** improves internal structure without intentionally altering observable behavior. Small test-guarded steps prevent brittle designs; never invoke "refactoring" to justify sweeping, evidence-free rewrites.

## 11. Test Quality: Flaky Tests Hide Real Bugs

A **flaky test** passes or fails inconsistently under conditions expected to be equivalent. It erodes Developer trust and tempts teams to **retry until green**, even when real product bugs exist.

| Possible Cause | Diagnostic / Improvement |
|---|---|
| Async timing | Poll/wait on real conditions with timeouts instead of fixed sleeps |
| Shared test data | Isolated fixtures, proper cleanup, or transactions |
| Order dependency | Make each test seed its own preconditions |
| Unstable external network/service | Separate contract/mock tests; schedule real integration checks |
| Real product race condition | Reproduce under control; inspect transactions/data and logs |
| Overloaded CI runners | Measure wait times, capacity, and resource limits |
| Wall clock, timezone, randomness | Inject controllable clocks, deterministic seeds, explicit config |

### 11.1. Policy for Handling Flaky Tests

1. Log the test, symptoms, frequency, and severity.
2. Separate product bugs from test or infra faults using evidence.
3. Assign an owner and review deadline.
4. If temporarily quarantined, document lost evidence and alternate verification.
5. Fix root cause, restore to main suite, and monitor across multiple runs.

**Never delete critical authorization or transaction tests just because they turn the pipeline red.** If a vital risk cannot be verified, the item may fail Done criteria.

## 12. Kanban Exposes Where Verification Stalls

Kanban adds **workflow visualization, WIP limits, pull policies, and wait-time metrics**. When quality piles up at Sprint end, a simplistic To Do / In Progress / Done board hides queues.

### 12.1. Illustrative Board

| Ready | Developing | Awaiting Review | In Review | Awaiting Test | In Testing | Done |
| --- | --- | --- | --- | --- | --- | --- |
| Improve search quality | Update cancel rule | Confirm workshop | Check permissions | Last-seat flow | Test cancel API | View workshop list |

These columns are illustrative. Real teams might merge review into development or tailor steps. **Model real queues that actually exist**, rather than adding columns purely for complexity.

### 12.2. State Transition Rules

- **Awaiting Review:** Code meets review entry criteria yet no reviewer has started.
- **In Review:** Someone is actively inspecting and giving feedback.
- **Awaiting Test:** Item ready to verify yet lacks capacity or environment.
- **In Testing:** Active verification work is underway.
- **Blocked:** Barrier halts next step; record reason, impact, and action.
- **Done:** Satisfies completion policy, not moved merely because Sprint is ending.

If every "Awaiting Review" card gets dragged into "In Review" just to look active, **data stops reflecting reality**.

### 12.3. Limiting WIP to Focus on Finishing

Suppose a team experiments with:

| Stage | Experimental Limit | Purpose |
|---|---:|---|
| Developing | 3 | Prevent starting endless new work |
| Awaiting + In Review | 2 | Encourage prompt reviews and fixes |
| Awaiting + In Testing | 2 | Prevent huge late testing batches |

These numbers **are examples only**, not Kanban mandates. When a limit is hit, **help finish open work, clear impediments, or shift capacity** rather than pulling new items. Never pressure unqualified reviewers to approve critical security changes just to clear WIP.

## 13. Metrics Signaling Quality Pileups

Counting end-of-Sprint bugs shows only part of the picture. Combine **workflow, risk level, and real outcomes**.

| Signal | Interpretation | Caution |
|---|---|---|
| **WIP in review/test queues** | How many items started without verification? | Can spike briefly from batch arrivals or item sizes |
| **Work item age** | How long has an open item been sitting in flow? | Compare against item type and start policies |
| **Cycle time** | Elapsed time from start to Done | Keep start/Done boundaries and DoD consistent |
| **Throughput** | Items completed per period | Item count does not automatically equal value |
| **Queue/blocked time** | Waits on reviews, environments, approvals, dependencies | "Blocked" tags rarely capture every hidden wait |
| **Open defects by severity** | Unresolved risks and defect age | Counting typos alongside data corruption misleads |
| **Escaped defects** | Bugs users hit post-release | Depends on usage volume, reporting ease, and observability |
| **Reopen/rework** | Work returning for fixes or retesting | Separate healthy learning feedback from failure rework |
| **Test & CI health** | Speed, reliability, coverage gaps | Passing tests prove only what actually ran |
| **User value** | Task completion, experience-hurting bugs, feedback | Outcomes reflect multiple factors beyond tests |

### 13.1. Two Pairs of Signals to Read Together

**Throughput rises, post-release bugs also rise:** Team may be cutting testing Corners wrongly; audit Done adherence and risk coverage.

**In-Sprint bugs found rise, production escapes drop:** May signal sharper early verification rather than worsening code. Check severity, feature scope, and multi-cycle trends.

Never reward/punish individuals based on bugs "created" or "found." That encourages hiding defects, under-reporting, and finger-pointing instead of improvement.

## 14. Separating Early-Caught Bugs From Accumulated Bug Debt

A bug caught via tests during coding and fixed immediately **is fundamentally different** from a known bug sitting untouched for three months with no owner or plan.

| Situation | What Matters |
|---|---|
| New test catches duplicate-registration logic in active PBI | Fix and verify before Done; extract fitting test lessons |
| Unresolved authorization flaw in feature under development | Do not mark feature Done while failing required quality |
| Minor UI flaw in already-released feature | Triage by user impact, risk, value, and priority |
| Production data bug threatening harm | Follow incident response policy, owners, and obligations |
| Low-impact legacy bug sitting ages untouched | Assign ownership and weigh cost/value; avoid meaningless stale SLAs |
| Bug "closed" simply because unreproduced on one laptop | Unverified; gather evidence and record conditions |

**Continuous quality does not mean fixing every bug strictly FIFO.** It demands risk-based triage and **never hiding bugs that breach committed quality**.

## 15. Bug Triage: Decide by Impact, Not Raw Volume

A sound triage policy clarifies **which bugs are urgent, which block Done, and which enter the Product Backlog for prioritization**.

### 15.1. Minimum Information for a Bug Report

~~~text
ISSUE ID / SUMMARY:
EXPECTED BEHAVIOR:
ACTUAL BEHAVIOR:
REPRO STEPS / ENVIRONMENT:
NON-SENSITIVE SAMPLE DATA:
AFFECTED USER SCOPE:
IMPACT: SAFETY / DATA / BUSINESS / UX:
URGENCY AND RATIONALE:
RELATED ITEM / INCREMENT:
LOGS / TESTS / EVIDENCE:
COORDINATING OWNER:
DECISION: FIX NOW / LINK PBI / MONITOR / WONTFIX:
RE-VERIFY WHEN:
~~~

This template aids communication, **not a mandatory Scrum artifact**. Skip full forms for trivial visual glitches when the team already communicates cleanly.

### 15.2. Risk-Based Handling Matrix

| Defect Category | Fitting Action | What to Avoid |
|---|---|---|
| **Data loss / leak / severe incident** | Protect users, trigger incident response, escalate promptly | Waiting until next Sprint Planning |
| **Defect breaking PBI's DoD** | Fix and verify before Done, or report PBI unfinished | "Close Done and spin off separate bug" to pad stats |
| **Significant user-impacting live bug** | Product Owner & stakeholders weigh value/risk; Developers assess options | Sizing effort while ignoring impact |
| **Minor bug with acceptable workaround** | Put in backlog with description & priority; review per policy | Hiding or leaving unowned forever |
| **Suspected bug lacking proof** | Gather telemetry, reproduce, run targeted monitoring | Declaring "no bug" after one clean run |

These levels are **examples**, not universal industry severity standards. Finance, healthcare, or regulated software may enforce stricter processes.

### 15.3. Open Bugs Need Aging and Review Policies

To prevent bug backlog rot:

- Agree who reviews open bugs and how often.
- Tag impact, risk, reproducibility, and owner.
- Separate bugs **blocking Done** from independent product work.
- Track **age of severe bugs** rather than raw total bug count.
- Periodically prune or re-evaluate stale bugs with valid workarounds.
- Never silently delete history or downgrade severity just to pretty up charts.

## 16. Verification Takes Real Capacity, Not Uncounted Spare Time

A root cause of late-cycle pileups is **estimating only coding time**.

A PBI can demand:

- Clarifying examples and acceptance criteria.
- Designing tests/fixtures and data.
- Writing code and unit tests.
- Reviewing and addressing feedback.
- Integrating with DB/external services.
- Testing error branches, permissions, and concurrency.
- Fixing bugs, regression, and checking operability.

Estimating "two days to code" misses most of the **real capacity required to build a finished Increment**.

### 16.1. Capacity-Grounded Planning

When pulling PBIs for a Sprint, Developers weigh **capacity, skills, support load, incidents, leave, dependencies, and completion history**—not raw story points or coding hours.

In Scrum, Developers own creating the Sprint Backlog plan and DoD-compliant Increments; Product Owner brings value and Product Backlog order; Scrum Master helps improve effectiveness and clear impediments.

**Never treat QA as an "end station" absorbing unlimited work.** Testing, review, and operations belong in slice refinement so the team coordinates capacity and prepares environments early.

### 16.2. Buffers and Uncertainty

No universal buffer percentage fits all teams. For unfamiliar items, integration risks, or bug-prone areas, surface **uncertainty and early risk-reduction options** like timeboxed spikes, contract tests, DB prototypes, or thinner technical slices.

## 17. Quantitative Example: How Testing Queues Balloon

Suppose a team runs a relatively steady flow with **roughly uniform story sizes** and a stable Done policy. This is a hypothetical teaching model, not a forecast for real projects.

### 17.1. Scenario Pushing Faster Than Verification Capacity

Across four weeks:

- Development sends **8 stories/week** to Awaiting Verification.
- Verification and rework finish an average of **5 stories/week**.
- Starting queue is zero.

| Week End | Stories Arriving in Week | Stories Finished in Week | Stories Remaining in Queue (Illustrative) |
| --- | ---: | ---: | ---: |
| 1 | 8 | 5 | 3 |
| 2 | 8 | 5 | 6 |
| 3 | 8 | 5 | 9 |
| 4 | 8 | 5 | 12 |

Total **32 stories sent to verification**, **20 stories reached Done**, leaving **12 stories waiting or incomplete** under this simple boundary.

\[
\text{Queue at end of week 4}=4\times(8-5)=12.
\]

This demonstrates **starting fast never compensates for lower finishing capacity**. Waiting stories also drift behind mainline changes, multiplying rework costs.

### 17.2. Experimenting With Finishing Priority

The team limits new arrivals into verification to **5 per week**, while fixing environments and integration so **verification completes 6 stories/week** while backlog remains:

- Starting from **12 queued stories**, maintaining 5 in / 6 out shrinks the queue by **1 story per week**.
- After four weeks in this simple model, **8 stories** remain queued.

\[
12 + 4\times5 - 4\times6=8.
\]

**Caution:** Cutting card handoffs is not an isolated goal. Lower **WIP and rework**, raising **quality Done capacity**—never stash half-baked code in hidden statuses just to make the "Awaiting QA" column look clean.

### 17.3. Raw Story Counts Can Mislead

If week 1 had eight tiny PBIs and week 2 had eight huge ones, **counts no longer represent equal work**. Pair counts with cycle time, work item age, work-type grouping, and risk info before concluding.

## 18. Automated Feedback Loops: Catching Bugs While Context Is Fresh

To avoid Sprint-end bottlenecks, CI and engineering checks must **run at a frequency matching change cadence**.

### 18.1. Layered Checks Working Together

| Stage | Fitting Checks | Decision Supported |
|---|---|---|
| **While developing** | Unit tests, formatter, fast lint, review/pairing | Proceed or fix immediately? |
| **Pull request / pre-merge** | Build, unit/component tests, fitting static/security checks | Safe to integrate change? |
| **On shared branch** | Integration/contract tests, artifact verification | Does integration hold? |
| **Pre-release / risk-based** | Heavy E2E, performance, security review, data migrations | Ready for target environment? |
| **Post-deploy** | Smoke tests, logs/metrics, user/incident monitoring | What needs fixing or further learning? |

**There is no need to run every check on every commit** if runtime slows feedback down; just specify explicitly when heavy suites run, who owns them, and which gates block which decisions.

### 18.2. When CI Turns Red

A practical policy:

1. Capture commit, failing check, and safe logs.
2. Classify code, test, dependency, or infra failure.
3. Appropriate owner prioritizes fix, rollback, or containing impact on mainline.
4. Re-run required checks post-fix.
5. Do not stack unverified changes onto a chronically red shared branch.
6. Inspect why the error escaped earlier checks.

The goal is **keeping signals reliable and mainline integratable**, never punishing individuals.

### 18.3. Quality Gates Must Tie to Risk

For example, the registration flow requires build, authorization tests, transaction tests, secret scanning, and review. High code coverage never proves capacity protection if **concurrency tests are absent**.

Granting an exception for a failing gate needs **evidence, scope, authorized approver, and restoration plan**. Never quietly bypass gates just to hit Done story counts.

## 19. Collaborative Accountability: Quality Is Everyone's Job

| Role / Perspective | Typical Quality Contribution | Must Not Turn Into |
|---|---|---|
| **Product Owner / domain expert** | Clarifies value, priority, and acceptable behavior; states user constraints | Signing off every line of code |
| **Developers** | Builds quality Increments, tests/reviews/integrates, self-manages plan and fixes | "Just write code and toss quality to QA" |
| **Testing specialist** | Designs verification, explores risks, preps data/environments, supports automation | End-stage funnel absorbing endless handoffs |
| **Scrum Master** | Coaches self-management, Scrum effectiveness, exposes systemic impediments | Ordering QA to go faster or lowering DoD to keep dates |
| **Security / ops / dependencies** | Early feedback on permissions, logs, recovery, configs, dependencies | Consulted only right before deploy |
| **Stakeholders** | Supplies product feedback, goals, and real constraints | Using authority to force incomplete work to Done |

In Scrum, **Developers** is the accountability comprising everyone creating the Increment, not merely code authors. Testing or other specialists may belong to Developers inside the Scrum Team structure.

### 19.1. Not Everyone Needs to Perform Every Test Type

Sharing quality ownership **does not mean** forcing unqualified people to sign off complex security, data, or compliance checks. Teams **pair across specialties, share knowledge, and move verification earlier**, avoiding single-person bottlenecks or dropped safeguards.

### 19.2. Language Shapes Behavior

Instead of saying **"QA found too many bugs so the Sprint is late"**, ask:

> "Which earlier step could have caught these bugs? Why were acceptance cases unclear? Where did verification queues build? How should we adjust slicing, tests, and collaboration so similar bugs stop repeating?"

That is **systemic learning**, not blaming the messenger.

## 20. Handling Unfinished Work or Bugs at Sprint End

Even strong teams occasionally finish a timebox with undone PBIs. Scrum **neither extends Sprints to finish lists** nor permits lowering DoD for prettier reports.

### 20.1. Honest Status Classification

| Actual State | Fitting Handling |
|---|---|
| PBI meets DoD | Part of Increment; eligible for release review |
| Code written yet lacks mandatory integration tests | **Not Done**, excluded from Increment |
| Critical bug violates DoD | Fix/verify or honestly report unfinished |
| Sub-slice of large PBI forms usable DoD-compliant slice | Clarify and report genuinely finished value honestly |
| Unfinished feature no longer holds value | Surface to Product Owner in Product Backlog; may drop |
| Urgent production incident | Handle immediately per incident process; never wait for Scrum event |

In Scrum, **work failing DoD returns to the Product Backlog for reconsideration**, neither marked Done nor auto-pushed into next Sprint. Product Owner manages backlog ordering; Developers contribute estimates on remaining work, risk, and feasibility.

### 20.2. Sprint Review and Retrospective Never Rubber-Stamp Bugs

- **Sprint Review:** Inspect genuinely complete Increments, Product Goal progress, feedback, and next steps. Never present non-DoD work as a Done Increment.
- **Sprint Retrospective:** Inspect ways of working, wait queues, recurring defects, and quality policies; pick a small, verifiable improvement.

Surfacing unfinished items at Sprint Review **is nothing to hide**. What harms teams is **masking risk, faking Done, or failing to fix root causes**.

## 21. Real-World Scenario: Workshop Team Bottlenecked at Sprint-End QA

A Scrum Team runs two-week Sprints. Sprint Goal:

> **Eligible learners can register for open workshops and see trustworthy status.**

They select four PBIs:

| PBI | Expected Value | Risks to Verify |
|---|---|---|
| A. Browse open workshops | Learners find suitable sessions | Seat counts accurate |
| B. Register for workshop | Learners self-register | Duplicate signups, last-seat races, permissions |
| C. View registration status | Confirm true outcome | Never leak others' data |
| D. Confirmation email | Cuts manual checks | Never send false status; handle failures |

### 21.1. Prior Sprint: "All Coded" Yet Not Done

- **Days 1–3:** Developers start all four PBIs without aligning concurrency examples.
- **Days 4–6:** Code finishes on isolated branches; reviews stall.
- **Day 7:** QA receives one massive batch; test environment is unready.
- **Day 8:** Two learners book the same final seat.
- **Day 9:** C leaks another user's registration status.
- **Day 10:** Team scrambles to fix, retest, and demo; D lacks email-failure testing.

Marking B, C, and D Done just for Sprint metrics would **mask unfinished quality**. Showing users false confirmation status can be worse than having no email yet.

### 21.2. Experimenting in the Next Sprint

The team agrees:

1. **Clarify A, B, and C with acceptance examples upfront**, especially concurrency and permissions.
2. **Slice vertically smaller** so reviews, integration, and testing occur within week one.
3. **Limit WIP**, finishing older items to DoD before starting new ones.
4. **CI runs risk-based unit/integration checks** on touched flows.
5. **Testing engages early** to ready test data and environments.
6. **Daily Scrum watches the Sprint Goal and aging items**, not who finished typing code.
7. **Product Owner sharpens priorities**, potentially deferring D unless mandatory for Sprint Goal or obligations.

### 21.3. Illustrative Daily Focus

| Timeframe | Focus | Expected Evidence |
|---|---|---|
| Day 1 | Clarify behavior and top risks | Acceptance examples, DoD alignment, test data |
| Days 2–3 | Slice A end-to-end | Integrated, tested, reviewed, and Done for A |
| Days 3–6 | Slice B covering authz and concurrency | Unit + integration tests, fast failure feedback |
| Days 5–8 | Slice C and re-verify B states | Permissions and related data checks |
| Days 8–9 | Pull D only if capacity and priority allow | Never start D while B/C face severe blocks |
| Day 10 | Increment review and process improvement | Count Done only where criteria genuinely pass |

This is **not a rigid schedule**, and windows overlap. If B uncovers a new risk, adapt per evidence rather than skipping tests to stick to days.

### 21.4. What to Check After the Experiment

Instead of claiming "we improved because we wrote more tests", ask:

- Did any items hit DoD mid-Sprint?
- Did review/test wait times drop?
- Did open PBI work item age shrink or stabilize?
- Were data/permission bugs spotted before Sprint end?
- Did QA and Developers collaborate earlier without overload?
- Did trial learners receive accurate status and understand the UI?
- For any unfinished PBIs, were logged reasons clear for next decisions?

## 22. Two-Sprint Improvement Experiment Plan

Pick one observable change rather than launching ten initiatives at once.

### 22.1. Baseline

Over one or a few recent Sprints, capture reliable baseline signals:

| Data | Purpose |
|---|---|
| PBIs reaching DoD by Sprint day | Reveal incremental finish vs. end-loaded spikes |
| Review/test WIP and work item age | Expose queues and aging work |
| Defect types, detection time, severity | Spot where late failures hide |
| Wait times for environments, dependencies, reviewers | Find non-coding bottlenecks |
| Post-release escapes and user feedback | Ensure speed never sacrifices quality |

Never guess historical numbers retroactively. If queue times weren't tracked, **start measuring now** and note comparison limits.

### 22.2. Experiment Hypothesis

> **If** we confirm acceptance examples early, slice PBIs smaller, and cap WIP in verification queues, **then** more slices will hit DoD earlier and Sprint-end defect pileups will shrink, **provided** core quality gates remain intact.

### 22.3. Execution Responsibilities

- Developers adapt slicing, finish work, and integrate early.
- Testing specialists co-design checks and test data upfront.
- Product Owner clarifies value, ordering, and acceptance criteria.
- Scrum Master helps surface impediments, feedback, self-management, and learning.
- Dependent teams supply needed environments, security guidance, or access.

### 22.4. Evaluation Criteria

After two Sprints, compare:

1. Mid-Sprint Done percentage **used only to observe trends**, never as a card-closing quota.
2. Work item age and review/test queue waits.
3. Severe defects discovered late.
4. Production escapes and rework volume.
5. Sprint Goal attainment and Increment quality.
6. Team collaboration experience and sustainable pace.

If QA columns look emptier while production bugs climb, **audit metrics and Done adherence**. If pre-merge bugs detected rise while production escapes drop, early feedback may be working.

## 23. Common Mistakes

| Misconception / Mistake | Why It Harms | Remedy |
|---|---|---|
| "QA owns final responsibility for all quality" | Builds queues and late feedback | Quality is collaborative ownership across Increment creators |
| "Dev Done means Done" | Distorts progress, hides unverified work | Done policy reflects real verified state |
| "Pushing lots of stories to test shows great progress" | Builds verification backlog and WIP | Track whole-flow Done and wait times |
| "Drop tests to hit deadline" | Shifts risk onto users and creates rework | Defer optional scope; never cut quality |
| "Integrating at Sprint end is easier to manage" | Bugs and conflicts explode too late | Integrate and review small changes frequently |
| "More E2E tests = safer software" | Slow, flaky suites missing core risks | Layer checks by defect mode and feedback speed |
| "100% coverage proves quality" | Tests may lack real assertions or integration | Use coverage as signal alongside risk checks |
| "Flaky? Just rerun until green" | Masks unreliable tests and real bugs | Investigate, fix root cause, track exceptions |
| "More early bugs caught means quality is falling" | Punishes transparency and early detection | Inspect timing, severity, and post-release escapes |
| "All bugs have equal priority" | Severe flaws get delayed behind cosmetics | Triage by impact and risk |
| "Closed bugs as individual Developer/QA KPI" | Encourages trivial bug splitting and blame | Measure system flow, quality, and user value |
| "Just add more QA staff at Sprint end" | Leaves oversized items and vague specs untouched | Engage early together, cap WIP, refine workflow |
| "WIP limits forbid helping teammates" | Defeats pull and swarming | Swarm to push aging items to Done within skill bounds |
| "Defer unfixed bugs as tiny tickets so PBI is Done" | Legitimizes non-DoD work | Be transparent that the PBI is incomplete |
| "Automated tests replace all human judgment" | Misses UX and unscripted risks | Combine automation with context-rich evaluation |
| "Waiting for review isn't WIP since coding finished" | Hides cycle time and pressures queues | Count WIP all the way to Done |
| "One Sprint trial proves an improvement" | Skewed by luck and shifting item types | Observe multiple cycles and note limits |
| "Keeping everyone 100% busy makes systems fast" | High WIP, context switching, long queues | Focus on finishing and cutting wait times |

## 24. Checklist to Prevent Quality Pileups

This template is strictly for **learning and workflow improvement**, not a mandatory Scrum artifact.

~~~text
BEFORE STARTING A PBI
[ ] User value and behavior clarified
[ ] Acceptance examples and key risks defined
[ ] Needed verification data/environment available
[ ] Item small enough to reach Done within cycle
[ ] Completion criteria and dependencies understood

DURING EXECUTION
[ ] Tests/reviews start early, not waiting for cycle end
[ ] Changes integrate and verify frequently
[ ] Discovered bugs fixed while context stays fresh
[ ] WIP and work item age visible
[ ] Blocked items log reason, collaborator, and review date
[ ] Avoid starting new items while older ones can finish first

BEFORE MARKING DONE
[ ] Behavior and risk-based checks verified
[ ] Zero remaining defects violating Done policy
[ ] Integration, permissions, data, and operability checked
[ ] Evidence and test outcomes traceable
[ ] Unfinished work displayed honestly

AT CYCLE END
[ ] Non-DoD PBIs excluded from Increment counts
[ ] Backlog defects triaged by impact and age
[ ] Product Backlog reviewed for value/risk
[ ] Retrospective picks one small evidence-backed improvement
[ ] Metrics never punish people for finding bugs

IMPROVEMENT EXPERIMENT
- Suspected bottleneck:
- Baseline evidence and risk:
- Hypothesis:
- Small change:
- Non-negotiable quality guardrails:
- Review point and evaluation criteria:
~~~

Do not turn this checklist into heavy paperwork for minor changes. Use it to remember **what must be verified early and what must never be skipped**, especially under schedule pressure.

## 25. Practice Exercise: Diagnosing End-of-Sprint Pileup

**Context:** A learning-platform team runs two-week Sprints delivering "Learner browses, registers, and cancels workshops." Done criteria require authorization checks, accurate data state, and integration.

End of day seven board snapshot:

| Item | Status | Work Item Age | Risk / Wait |
|---|---|---:|---|
| A. Browse open workshops | Done | 3 days at finish | Integrated and verified |
| B. Last-seat registration | Awaiting integration test | 6 days | Lacks concurrent request test |
| C. View my registrations | Awaiting review | 5 days | Only reviewer handling incident |
| D. Self-cancel workshop | Developing | 4 days | Cancellation cutoff rule unclear |
| E. Confirmation email | Awaiting environment | 7 days | Partner sandbox unready |
| F. Advanced workshop filter | Developing | 2 days | Optional, non-core |

Developers want to pull two more small PBIs to "avoid wasting time", while the Product Owner wants all six demoed on the final day. Someone suggests **marking B and C Done upfront so metrics look good, then testing later**.

### Questions

1. What signs of **queues and quality pileups** appear?
2. Among the six PBIs, which are genuinely Done per given facts?
3. Why is B not Done even though code is written? Which test must run and why?
4. For C, how can the team support review without handing approval to unqualified reviewers?
5. For D, what business rule needs immediate clarification?
6. For E, what slicing or alternate verification options belong in talks with PO and partner?
7. How would pulling two extra PBIs affect WIP and cycle time while B/C/E wait?
8. If F is optional, how might scope be negotiated to protect B/C/D quality?
9. Why does marking B/C Done and opening separate bugs violate DoD?
10. With Sprint end near, how must the Scrum Team handle non-DoD PBIs?
11. Pick **one small improvement experiment** for next Sprint and state metrics to watch.
12. Which bug types demand immediate incident handling instead of waiting for Sprint Planning?

### Suggested Analysis

**B** carries unverified data-consistency risk; **C** waits in review; **D** has business ambiguity; **E** waits on an environment. These have distinct root causes and cannot be lumped into "QA is slow." **A** is the sole confirmed Done PBI; F is in progress and unnecessary for trustworthy registration.

Actions the team can take:

- Prioritize writing and running concurrent-request integration tests for B, checking final database state.
- Review C early with qualified peers, sharing knowledge to lower single-reviewer bottlenecks.
- Clarify cancellation cutoff rules for D with the Product Owner using examples.
- Confirm whether E is mandatory; verify isolated logic and stub/contract tests where useful, yet **never claim real integration is verified**.
- Hold off pulling extra work; swarm to finish B/C/D before F per Sprint Goal and capacity.
- Protect DoD; never call unverified work an Increment.

**When the timebox ends**, non-DoD work returns to the Product Backlog in Scrum; never extend Sprints to finish lists. Meanwhile, review WIP policies, wait metrics, test readiness, and PBI slicing in Sprint Retrospective.

## 26. Key Takeaways and Self-Check

**Preventing end-of-cycle defect and verification pileups** never starts by demanding QA "test faster." It starts with **how the team clarifies needs, slices work, integrates, reviews, tests, fixes, and defines Done**. When verification lives inside every PBI, teams receive early feedback, shrink queues, protect quality, and ship genuinely valuable Increments.

Principles to uphold:

1. **Never separate quality from development:** Review, testing, integration, and bug fixing are part of finishing a slice.
2. **Never mark Done before meeting standards:** "Code complete" and "completed Increment" are distinct states.
3. **Watch whole-system flow:** Shrink WIP and wait times; prioritize finishing over starting just to keep people busy.
4. **Prevent defects early by risk:** Acceptance examples, TDD, CI, integration/security tests, and fitting specialists.
5. **Triage transparently:** Not all bugs are equal; dangerous bugs trigger immediate action, minor ones get owners and review dates.
6. **Measure to learn, not blame:** Combine wait times, work item age, escaped bugs, and user feedback.
7. **Improve incrementally:** Run small experiments with before/after data, never trading quality to polish charts.

Self-check questions:

1. Why does moving many cards to "Awaiting QA" not mean faster value delivery?
2. What root causes typically push bugs and testing to Sprint end?
3. How do user stories with crisp acceptance criteria uncover problems early?
4. Contrast technical-layer tasks with vertical value slices.
5. What role does Scrum's DoD play in preventing "fake Done"?
6. When are unit tests insufficient, requiring integration or security tests?
7. How do TDD and CI reduce rework, and what are their limits?
8. How do WIP and work item age reveal verification backlogs?
9. Why can a flaky test signal a real quality hazard?
10. When bugs found in-Sprint rise yet production escapes fall, how should that be interpreted?
11. Why are closed-bug counts unsuitable as individual KPIs?
12. What happens when a PBI misses mandatory checks at Sprint end?
13. How do shift left and shift right complement each other?
14. Name one small experiment cutting review/test queues without lowering quality.
15. Who must participate so quality becomes shared collaboration rather than a final QA gate?

Before pulling another PBI, ask: **"What work is currently waiting for verification, what blocks it from reaching Done, and can we finish one valuable slice together without sacrificing quality?"** Asking that daily helps teams **deliver trustworthy software incrementally, learn from early feedback, and improve continuously** instead of discovering mountains of unfinished work at cycle end.
