# Maintaining Completion Criteria Under Deadline Pressure

## 1. A Sprint Is Ending Soon: Is "Almost Done" Actually Done?

An online learning platform team prepares to open registration for a free study program. Only two workdays remain in the Sprint while most of the UI and API are built. A campaign manager suggests:

> "The launch date is locked. Mark it Done and release now; we'll test duplicate-enrollment bugs and check permissions next Sprint."

This proposal sounds pragmatic, yet risks direct harm: one learner registers twice, account A reads account B's data, or the UI shows success even though storage failed. While software carries those risks, relabeling "in testing" to "Done" **does not make it finished product**.

In Scrum, the **Definition of Done (DoD)** is a formal description of the state of the **Increment** when it meets the quality measures required for the product. DoD is the **commitment of the Increment**, giving everyone a shared understanding of completed work. If a Product Backlog Item (PBI) fails DoD, it **cannot be considered part of an Increment**.

Deadline pressure raises a far more important question than "how do we close every ticket?":

> **Which valuable slice can genuinely finish, stay safe, and satisfy quality criteria before the deadline? And if not possible, what must the team make transparent and re-decide?**

This topic belongs to the **Continuous Quality** chapter of **AGILE_DEVELOPMENT**. Agile thinking does not embrace change by cutting quality—it delivers results incrementally, gathers early feedback, adapts plans, and improves workflow. User stories, backlogs, Scrum, Kanban, and XP practices work together toward this end.

## 2. Distinguishing Commonly Confused Concepts

As deadlines loom, discussions turn chaotic when "done", "accepted", "released", and "goal met" get used interchangeably.

| Concept | Question to Answer | Course Enrollment Example |
| --- | --- | --- |
| **Acceptance criteria** | Which specific behavior must a PBI exhibit? | Resent requests do not create duplicate active enrollments |
| **Definition of Done (DoD)** | Which essential quality criteria make work part of an Increment? | Required tests pass, cleanly integrated, access controls verified |
| **Sprint Goal** | Why does this Sprint hold value; what shared outcome does the team pursue? | Learners can register for free courses and see accurate outcomes |
| **Sprint Backlog** | What do Developers plan to build and how to reach the Sprint Goal? | Selected PBIs and plan to deliver the Increment |
| **Release criteria** | What extra conditions apply before exposing to live users? | Ops approval, campaign dates, contractual terms if applicable |
| **Deadline** | By when is a decision or outcome needed? | Date the program opens registration |
| **Definition of Ready (DoR)** | What team agreement signals a PBI is clear enough to start? | Enrollment rules and business questions clarified |

**DoR is not a mandatory element of the Scrum Guide**, whereas **DoD is the official commitment of the Increment**. Acceptance criteria are clarified per PBI by stakeholders, yet never replace DoD. Release criteria depend on product and organization, not automatically identical to DoD.

### 2.1. A PBI Passing Acceptance Criteria Yet Failing DoD

The feature displays "Enrolled" cleanly on normal cases. However, integration tests for persistence failures have not run. It may satisfy several acceptance examples yet **cannot be considered Done** if those checks belong to applicable quality standards.

### 2.2. A Done PBI Does Not Mean the Sprint Goal Is Met

A team might finish three PBIs covering UI, configs, and logging while end-to-end enrollment still fails. **Done PBI counts alone never prove the Sprint Goal is met**, since the goal represents a cohesive valuable outcome.

### 2.3. Done Does Not Equal Publicly Released

A DoD-compliant Increment is **usable** in product-quality terms. Teams may release whenever fitting, even prior to Sprint Review; Sprint Review is not a mandatory release gate. Yet organizations may enforce operational controls, approvals, or deployment windows. Therefore:

- **Fails DoD:** Never call it a completed Increment or release it as finished functionality.
- **Meets DoD:** Qualifies as part of a completed Increment, while user release still follows applicable decisions and release policies.

## 3. Why Does DoD Matter More Under Rising Pressure?

DoD acts as a **protective boundary for outcome trustworthiness**. It prevents a common trap: everyone using "Done" to mean different things.

| Without Shared Completion Standards | With Clear, Respected DoD |
| --- | --- |
| "Developer finished coding" gets treated as feature complete | Everyone knows what is verified and integrated |
| Testing, security, or operations get pushed to the end | Necessary activities are budgeted into reaching Done |
| Rosy progress charts hide piles of half-finished work | Sprint Backlog exposes what is Done vs. still risky |
| Bugs erupt when opened to users | Many risks surface early during development |
| Next Sprint pays rework costs for last Sprint's shortcuts | Incremental delivery stays sustainable |
| Arguments erupt over "who promised it was finished?" | Completion rests on shared evidence and standards |

No DoD guarantees zero bugs; that is unrealistic. DoD is an **established quality floor for the product**, evolving as teams uncover new risks or raise bars. Yet it must be applied **honestly and consistently**, never deleted as an optional item on the last day.

### 3.1. Deferring Risk Never Automatically Saves Time

Suppose a team skips authorization tests to save half a day. Post-release, a permission bug surfaces. Now the team must:

1. Run incident response and contain ongoing harm.
2. Audit data and impact scope.
3. Patch code, retest, and deploy fixes.
4. Notify affected users or authorities where required.
5. Pause other valuable work and rebuild trust.

**No test suite catches every possible bug**, yet vital checks drastically cut the odds of known risks escaping. A "fast today" shortcut often makes true value delivery slower in coming weeks.

### 3.2. DoD Is Not an Excuse for Needless Bureaucracy

Conversely, DoD should not bloat into an endless list of irrelevant tasks. Anchor it to **risk and needed product standards**. If organizational DoD standards apply, the Scrum Team meets them at minimum. Otherwise, the Scrum Team defines a fitting DoD. Multiple Scrum Teams on one product must agree on and follow **one shared DoD**.

A strong DoD is concrete enough to verify without forcing one rigid ceremony onto trivial edits. Saying "applicable security checks pass" works better than "every tweak runs the same massive test harness", provided mandatory obligations stay intact.

## 4. What Does Scrum Specify Under Deadline Pressure?

During a Sprint, Scrum sets clear boundaries:

- **No changes are made that would endanger the Sprint Goal.**
- **Quality does not decrease.**
- **The Product Backlog is refined as needed.**
- **Scope may be clarified and renegotiated with the Product Owner as more is learned.**

This does not mean "freeze every selected PBI." The Scrum Team aligns around the Sprint Goal; Developers adapt their execution plan and renegotiate scope with the Product Owner. What must never happen is **trading quality for pretty paperwork progress**.

### 4.1. Scrum's Three Commitments

| Artifact | Commitment | Role Under Pressure |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Preserves long-term direction for priority choices |
| **Sprint Backlog** | **Sprint Goal** | Holds single objective showing what matters most first |
| **Increment** | **Definition of Done** | Guards the quality floor of truly completed work |

A Sprint Backlog can adapt **How**, reorder tasks, and clarify **What**. Adaptation never means dropping quality standards just to check off an original task list.

### 4.2. If a PBI Misses DoD at Sprint End

Per the Scrum Guide, if a PBI fails DoD, it **cannot be released or even presented at the Sprint Review as part of an Increment**; it returns to the Product Backlog for future consideration. Status must stay truthful.

The team can discuss unfinished work, risks, and insights during Sprint Review. What is strictly barred in spirit is **passing off undone work as a finished Increment**.

Never auto-carry incomplete PBIs wholesale into the next Sprint like a fixed promise. The Product Owner continues managing the Product Backlog; at the next Sprint Planning, Developers select work via conversation and realistic capacity forecasts.

### 4.3. If the Sprint Goal Truly Becomes Obsolete

If the Sprint Goal becomes **obsolete**, Scrum allows canceling the Sprint, and **only the Product Owner** holds authority to cancel. A slow PBI or misestimation does not automatically make a Sprint Goal obsolete; teams first inspect, adapt, and negotiate scope.

### 4.4. Product Development Always Has Real-World Constraints

Scrum does not erase security, legal, contractual, operational, or safety mandates. When a deadline touches binding obligations, escalate to proper organizational authorities rather than assuming "Agile lets us stay flexible."

## 5. Making Sound Trade-Offs: Scope, Time, Capacity, and Risk

Near deadlines, teams juggle four variables:

1. **Scope:** how much valuable behavior can ship?
2. **Time:** when is an Increment or release decision needed?
3. **Capacity:** which skills, environments, and access are available?
4. **Quality and risk:** which conditions cannot be compromised?

Remember: **essential quality must never become an arbitrary cut variable**. Instead, teams choose **smaller scope genuinely completed**, sharpen priorities, limit WIP, and rebalance effort reasonably.

| Option | What Can Be Done? | Condition to Preserve |
| --- | --- | --- |
| **Trim feature scope** | Defer secondary emails, dashboards, or advanced filters | Remaining slice delivers meaningful value without dropping mandatory controls |
| **Slice PBIs vertically** | Ship one working UI-to-data user flow | Each Done slice meets DoD independently |
| **Reorder work** | Prioritize integration testing and reviews on nearly-Done items | Never endanger Sprint Goal |
| **Adjust collaboration** | Pair, swarm bottlenecks, shift capacity off low-value items | Respect skills, permissions, and sustainable pace |
| **Limit WIP** | Stop starting new work; focus on finishing | Never hide active items or massage stats |
| **Negotiate dates/scope with stakeholders** | Transparently share feasible outcomes and alternatives | Proper authority; zero hidden risk |
| **Withhold unsafe release** | Keep product safe; pick alternative operational plan | Report accurately what passed and failed |

**Overtime** can occur in exceptional cases per policy and authorized decisions, yet is never a default fix for overloaded plans. Chronic crunch drives more bugs, poorer judgment, and unsustainable delivery.

### 5.1. "Cutting Scope" Differs From "Cutting DoD"

Suppose an initial PBI includes: course registration, in-app confirmation, notification email, and campaign analytics.

- **Valid scope cut:** If emails and analytics are non-essential to the Sprint Goal or commitments, agree with the Product Owner to deliver registration and in-app confirmation first.
- **Invalid quality cut:** Skipping authorization checks, skipping duplicate-enrollment tests, or letting UI show fake success to save time.

Scope can shrink **around value**; DoD still governs **whatever is called complete**.

### 5.2. Does "Cutting Tests" Always Equal Cutting DoD?

Never assume every legacy test ever written is sacred, nor quietly drop tests under pressure. Distinguish:

- Tests required by DoD, safety, or quality mandates: **cannot be skipped to declare Done**.
- Redundant, obsolete tests guarding zero real risk: may be **intentionally pruned** with evidence and alignment.
- Broken or flaky tests: must be fixed to **keep evidence reliable**; endless reruns or silent quarantine leave risk unresolved.

Improving test efficiency is engineering discipline; **hiding verification gaps** is lowering quality.

## 6. Decision Tree When Deadlines Loom

Use this decision path to avoid impulsive shortcuts:

~~~mermaid
flowchart TD
    A["Little time left before deadline"] --> B["Check Sprint Goal, Done work, and risks"]
    B --> C{"Core value slice meets DoD?"}
    C -->|"Yes"| D["Check release criteria and usable scope"]
    C -->|"No"| E["Identify missing DoD criteria and behavior"]
    E --> F{"Can a valuable slice finish within remaining capacity?"}
    F -->|"Yes"| G["Cut WIP, swarm to build and verify that slice"]
    F -->|"No"| H["Consult PO and authorities on scope/date"]
    G --> I{"Actually meets DoD?"}
    I -->|"Yes"| D
    I -->|"No"| H
    H --> J["Keep undone work transparent; pick next plan"]
    D --> K{"Meets applicable release criteria?"}
    K -->|"Yes"| L["Controlled release where fitting"]
    K -->|"No"| M["Keep Increment Done and resolve release gates"]
~~~

This flowchart does not replace specialist judgment. Serious safety incidents or legal breaches demand authorized response immediately even mid-flow.

### 6.1. Ask With Evidence, Not Feelings

Avoid "just a few tiny bugs left." Say instead:

> "Enrollment currently persists in single-user trials. Concurrent dual-request tests still fail, creating two active records. That fails our Done bar for enrollment. The team is assessing fix and re-verification effort before launch."

Specific behavior, check status, and impact inform far better decisions than subjective guesses like "90% done."

## 7. Defining Clear DoD Before Pressure Hits

DoD must be understood **from day one**, not cracked open at Sprint end. Effective DoDs state verifiable quality standards applied to the product's Increment.

### 7.1. Illustrative DoD for an Online Learning Platform

| Quality Area | Example Applicable Condition | Evidence Type |
| --- | --- | --- |
| **Business accuracy** | Core behaviors and agreed error cases verified | Acceptance tests, business example reviews |
| **Code & structure** | Changes reviewed per policy; no severe known structural flaws | Pull requests, relevant static checks |
| **Integration** | UI, API, data, and dependent services cooperate | Integration/contract tests |
| **Regression** | Core flows remain unbroken across risk scope | Appropriate regression suites |
| **Security & authz** | Access controls and applicable safety checks pass | Security reviews, authorization tests |
| **Data** | Schema/migration changes safe; existing data intact | Migration tests, consistency checks |
| **Accessibility** | UI meets applicable accessibility criteria | Technical and usability checks |
| **Operations** | Config, monitoring, and error handling ready per standards | Smoke tests, logs/metrics, needed docs |
| **Transparency** | Status and open issues never hidden | Pipeline outcomes, reviews, risk notes |

This is an **illustrative table**, not a mandatory Scrum checklist for every product or edit. Actual DoD depends on product quality needs and organizational standards, without forcing identical checks onto every trivial PBI.

### 7.2. How Precise Must "Tested" Be?

Vague rules like "tested" invite "I clicked it once." Clarify:

- Required test types matching item risk.
- Sufficiently representative environment and data.
- How results are logged and failures handled.
- Review and sign-off responsibilities.
- Protocol when environments are down or tests turn flaky.

No need to hardcode CLI commands inside DoD. Store execution details in pipelines or engineering guides while keeping **criterion meaning consistent**.

### 7.3. Can DoD Evolve?

DoD can **improve** as teams learn new risks, technologies, and quality expectations. For instance, after a duplicate-enrollment bug, teams add concurrency checks to relevant standards.

That differs completely from **lowering standards mid-crunch**. Inside a Sprint, quality never decreases. Proposed DoD edits require clear rationale, organizational alignment, and impact analysis—rewriting criteria never makes an unresolved bug vanish.

## 8. Vertical Slicing: Deliver Less Scope, Finish Completely

A frequent planning mistake splits work by technical layers:

~~~text
PBI 1: Build full enrollment UI.
PBI 2: Build full enrollment API.
PBI 3: Build schema and migrations.
PBI 4: End-of-Sprint cross-system test.
~~~

Notice the first three PBIs can report "done" while learners **still cannot enroll**. This amplifies integration risk and pushes testing to the end.

Split by **usable vertical slices**:

~~~text
Slice A: Logged-in learner enrolls in a free course
         and sees accurate confirmation status.
Slice B: Learner views newly enrolled course in My Courses.
Slice C: Learner sees clear handling of error or duplicate states.
Slice D: Learner receives confirmation email or campaign stats if valuable.
~~~

Practical slicing must honor **mandatory conditions**. If duplicate prevention and access control belong to Slice A's quality floor, never split them into "do after A is Done." A vertical slice can stay small in features while staying **accurate and safe for that scope**.

### 8.1. Example: Trimming Scope Without Trimming Safety

Initially the Product Owner wants:

1. Enroll in free course via UI.
2. Accurate status confirmation.
3. Confirmation email.
4. Admin enrollment analytics.
5. Campaign filter controls.

If the Sprint Goal is "learners enroll in free courses and trust the confirmation", negotiate **prioritizing 1–2** with full DoD verification. Items 3–5 remain in the Product Backlog for later **if not binding constraints or essential goal conditions**.

### 8.2. Be Careful With "Minimum Viable"

"Viable" never means "skip testing." Minimum scope must remain usable for its intended purpose and **meet applicable quality criteria**. If data loss or account exposure looms, trimming features never permits ignoring those risks.

### 8.3. Don't Split Just to Inflate Done Counts

Splitting one indivisible behavior into ten tickets—"API done", "UI done", "DB done"—inflates **apparent throughput** without adding value. Use technical tasks for planning if helpful, yet **Increments and DoD** measure true finished product.

## 9. End-to-End Example: Two Days Before Enrollment Opens

### 9.1. Hypothetical Context

A Scrum Team runs ten-day Sprints. Sprint Goal:

> "Logged-in learners can enroll in free courses and receive trustworthy confirmation before program launch."

End of workday eight, two days left:

| PBI | Actual Status | Risk to Goal |
| --- | --- | --- |
| **A — Save enrollment** | Basic case works; concurrent test catches duplicates | **Not Done**, major consistency bug |
| **B — In-app confirmation** | UI confirms on API success; timeout display unclear | **Not Done**, risks false message |
| **C — Enrolled course list** | Meets DoD for agreed rules | **Done**, yet insufficient alone for Sprint Goal |
| **D — Confirmation email** | Not started; external email service unready | Unclear if mandatory by value or commitment |
| **E — Campaign report** | Prototype exists; unintegrated and untested | Not Done; peripheral to Sprint Goal |

A stakeholder says "C is Done, A and B are almost done—let's ship." The Scrum Team checks **essential conditions for core behavior**, not ticket counts.

### 9.2. Actions Developers Can Take Proactively

Developers inspect the Sprint Goal, Sprint Backlog, and CI status:

1. Pause **starting E**; focus entirely on A and B.
2. Pair two people on fixing duplicate writes and adding reproduction tests.
3. Have one person resolve B's timeout and unconfirmed state.
4. Pull qualified peers into reviews, integration checks, and authorization tests.
5. Update Sprint Backlog visibly with blocks, risks, and next steps.

Self-management means Developers choose **How** and adapt plans—not declaring quality met while tests stay red.

### 9.3. Questions to Discuss With the Product Owner

The Product Owner helps clarify:

- Is email D strictly mandatory for launch, or secondary value?
- Can we ship enrollment + in-app confirmation first and email later?
- If safety criteria fail before launch day, which operational/business fallback applies?
- What status messaging prevents learners assuming they succeeded falsely?

Contractual, legal, or operational questions beyond PO and Developer authority escalate to fitting decision-makers.

### 9.4. Two Honest Outcomes

**Outcome 1 — A and B meet DoD before deadline:** Scrum Team presents the Increment for the core enrollment flow; public release still checks applicable release criteria. Unfinished D and E are not counted as completed Increments. Sprint Goal status reflects actual results.

**Outcome 2 — A still fails duplicate-enrollment checks:** Never mark A Done or ship as finished. Team exposes the risk and proposes authorized options: delay feature activation, run a controlled interim intake process, narrow launch messaging, or adapt product plans. **Never gamble learner data just to project schedule compliance.**

### 9.5. Gherkin Clarifying Key Acceptance Criteria

~~~gherkin
Feature: Free course enrollment

  Scenario: Successful enrollment and accurate confirmation
    Given the learner is logged in
    And course "Introductory Java" is open for free enrollment
    And the learner has no active enrollment for this course
    When the learner enrolls in "Introductory Java"
    Then the system persists one valid enrollment
    And the UI confirms enrollment succeeded

  Scenario: Two near-simultaneous requests
    Given the learner is logged in
    And course "Introductory Java" is open for enrollment
    When two enrollment requests for the same course arrive near-simultaneously
    Then the system does not create two duplicate active enrollments
    And responses follow agreed business rules

  Scenario: Persistence outcome unconfirmed
    Given the service cannot confirm saving the enrollment
    When the learner submits an enrollment request
    Then the UI never asserts definitively that enrollment succeeded
    And the learner receives appropriate guidance to check or retry

  Scenario: No viewing another account's enrollment data
    Given learner A is logged in
    And an enrollment belongs to account B
    When A attempts to view B's enrollment details
    Then the system denies access per authorization policy
    And reveals no private data of B
~~~

Gherkin is a **behavior description**, not executable tests on its own without data setup, test glue, and environments. These scenarios are **illustrative examples**, never replacing DoD or broader product obligations.

## 10. Daily Habits Preventing Late-Sprint Quality Pileups

DoD holds up only when needed work lives **inside daily flow**, never queued at Sprint end.

### 10.1. Before Pulling a PBI

- Clarify key business examples and open questions.
- Check API, data, permission, environment, and people dependencies.
- Budget full work **to Done** against DoD, not just typing code.
- Slice PBIs thin enough for early feedback and cross-system testing.
- Flag risks needing a **timeboxed spike** before deep commitments.

### 10.2. During Execution

- Write or update fitting tests alongside new behavior.
- Integrate small changes continuously.
- Review and verify continuously rather than waiting for a "QA day."
- Monitor items stalled in review/CI or blocked.
- When bugs hit, fix root cause and verify rather than faking green status.
- Swarm to finish nearly-Done slices before pulling more work.

### 10.3. At Daily Scrum

Daily Scrum is Developers' 15-minute event to inspect progress toward the **Sprint Goal** and adapt the **Sprint Backlog**. Helpful prompts:

1. Which Increment pieces are **genuinely Done**?
2. Which quality criteria currently threaten core value?
3. Is work stalled in review, testing, data, or environments?
4. Which item can we swarm to finish today before starting new work?
5. Do any scope questions need Product Owner alignment?

**Daily Scrum is not a status report to the Scrum Master or managers.** Developers choose any effective format that produces an actionable plan toward the Sprint Goal.

### 10.4. At Sprint Retrospective

If every Sprint ends with "tests failed on the last day", hunt systemic causes:

- Oversized stories or hidden dependencies?
- Integration tests run only at the end?
- Unstable environments?
- Single-person review bottlenecks?
- Vague DoD omitted from capacity plans?
- Excess WIP preventing items from finishing?

Retrospectives should conclude with **feasible improvements** paired with ways to check effectiveness in coming Sprints.

## 11. XP Practices That Protect DoD Under Tight Timelines

**Extreme Programming (XP)** offers engineering disciplines enabling safe changes even when plans shift fast.

| Practice | Continuous Quality Benefit | Warning |
| --- | --- | --- |
| **Test-Driven Development (TDD)** | Clarifies behavior and speeds change feedback | Does not replace integration, business, or risk-based security checks |
| **Continuous Integration (CI)** | Catches merge errors early across contributors | CI running only on long isolated branches still risks late integration pain |
| **Pair programming** | Shares context, catches design/logic bugs at creation | Not every task requires pairing |
| **Refactoring** | Cuts complexity and change cost while guarding behavior | Never means wholesale rewrites for architectural whim |
| **Simple design** | Avoids unneeded complexity and unused features | Never means dropping data constraints or error guards |
| **Small releases** | Delivers small value often for fast feedback | Every released slice must still meet quality standards |
| **Collective ownership** | Removes single-person bottlenecks | Must still honor permissions and security rules |

### 11.1. TDD and Duplicate Enrollment

Before fixing duplicate writes, Developers can write a failing test simulating two concurrent requests. After adding proper data-layer consistency mechanisms, re-running the test proves the fix.

Note: pure unit tests never validate real database concurrency mechanics. Add **integration/concurrency tests** at the risky boundary where relevant.

### 11.2. CI Means More Than "Green Lights"

A green pipeline proves only **configured checks** passed under test conditions. If authorization tests are absent, green CI never proves permissions hold. If flaky tests get rerun to green, trust collapses.

When CI goes red:

1. Isolate whether failure is code, data, environment, or tooling.
2. Keep unmet status transparent.
3. Fix or revert per policy to restore healthy shared mainline.
4. Re-verify required criteria.
5. Strengthen tests or workflow to prevent repeats.

### 11.3. Risk-Aligned Multi-Layer Checks

| Layer | Verification Example | What Remains Unproven |
| --- | --- | --- |
| Unit test | Rule returning duplicate status | DB prevents duplicates under real concurrency |
| Contract test | Frontend interprets real API status codes | End-to-end user flow works |
| Integration test | API, data, and test environment cooperate | Product UX is intuitive |
| Acceptance/E2E | Learner enrolls and sees accurate outcome | Security or ops readiness across all edge cases |
| Security test/review | Accounts and data protected across applied risks | Zero vulnerabilities exist anywhere |
| Observability/smoke | Post-release catches critical failures | User outcomes improved |

There is no universal "Agile test count or coverage percentage." **Select evidence by risk and DoD**, keeping feedback loops fast.

## 12. Kanban Exposes Where Quality Is Bottlenecked

Inside a Sprint or Kanban system, visualize flow explicitly:

~~~text
Ready           Developing            Review / CI        Testing          Done
--------------- --------------------- ------------------ ---------------- ---------------
Extra email     Handle repeat signup  Fix API status     Permissions      Course list
Reports         Confirm network fail  Data migration
~~~

When items stack up in **Review/CI** and **Testing**, Developers pulling new items only inflates WIP without creating Done Increments.

### 12.1. Signals Worth Watching

- **WIP:** How many items started yet remain undone?
- **Work Item Age:** How long has each open item been sitting since starting?
- **Cycle Time:** How long did Done items take from start to finish?
- **Throughput:** How many items genuinely hit Done per interval?
- **Blocked Time:** How long did dependencies stall progress?
- **Test/review queues:** Are quality steps forming the constraint?

**Work Item Age is not percentage complete.** An item in flight for nine days does not mean 90% Done or finishing tomorrow.

### 12.2. Visualizing to Choose Action

Example:

| Item | Current Age | Status | Helpful Action |
| --- | ---: | --- | --- |
| A — Prevent duplicates | 7 days | Awaiting integration test | Prioritize test environment and data |
| B — Network error feedback | 5 days | Review | Qualified peer assists review and test |
| C — Secondary email | 1 day | Developing | Pause if A/B block goal |
| D — Course list | Done | Meets DoD | Preserve evidence; never reopen just to boost counts |

A sound move may be **pausing C to finish A and B together**, per goal criticality and scope authority. That outperforms "keeping everyone 100% busy" while quality queues choke.

## 13. Do Feature Flags and Staged Releases Protect Quality?

**Potentially yes**, when isolating exposure or decoupling code integration from user activation. Yet flags never transform subpar code into Done.

### 13.1. A Valid Use Case

Core enrollment meets DoD while secondary emails remain unfinished. With proper value and constraint approval, the team ships the **DoD-compliant core flow** while keeping emails disabled and clearly uncounted as Done.

### 13.2. An Invalid Use Case

Enrollment still allows duplicate records. The team toggles a flag for "a small group" lacking containment just to claim on-time launch. **Limited rollout never makes a serious data defect acceptable.**

### 13.3. Risks of Feature Flags

- Combinatorial on/off states hard to test completely.
- Misconfigured environments exposing features prematurely.
- Old and new branches coexisting long-term, hurting maintainability.
- Inconsistent user states during mid-session flag flips.
- Missing observability or safe rollback paths.

Maintain policies to test active combinations, restrict flag permissions, and remove stale flags. Never equate **feature flags** with **DoD exemption**.

### 13.4. Distinguish Increment Done From Release-Ready Accurately

An Increment meeting DoD yet held for marketing timing remains completed product work. Unfinished code sitting on a branch, behind a flag, or on staging **is still not Done**.

## 14. Continuous Quality on High-Risk Changes

Deadlines apply maximum pressure exactly where mistakes cost most.

| Change Type | Typical Risk | Controls & Evidence to Consider |
| --- | --- | --- |
| **Payments** | Wrong charges, duplicate ledger entries | Transaction invariants, idempotency, failure tests, reconciliation |
| **Permissions** | Cross-account data leaks | Server-side authz, permission tests, security review |
| **Data migrations** | Lost or corrupted legacy records | Migration/recovery plan, representative data trials |
| **API integration** | Client/server contract drift | Contract tests, compatibility strategy |
| **Concurrency** | Lost updates, inconsistent state | Concurrency/integration tests, fitting DB constraints |
| **Operability** | Blind outages post-deploy | Logs/metrics, smoke tests, observability, incident readiness |
| **Performance** | Bottlenecks under campaign surges | Load testing matching requirements and real capacity |
| **Accessibility** | Users locked out of core tasks | Accessibility checks per applicable standard |

For example, duplicate-enrollment checks are mandatory on state writes yet unnecessary for background color tweaks. Continuous quality requires **risk triage**, not forcing every tiny tweak through identical heavy hoops.

### 14.1. Genuine Emergencies

During active production harm, teams may invoke **emergency/hotfix procedures** with dedicated decision rights and controls. That never means "turn off all checks for speed."

A safe emergency path includes:

1. Assess impact severity and incident command ownership.
2. Contain ongoing harm first, e.g., disable faulty paths via approved controls.
3. Verify the fix proportionally to risk and mandatory obligations.
4. Obtain authorized sign-off, monitoring, and recovery plans per policy.
5. Post-incident, analyze root causes and harden DoD/pipelines where needed.

**Emergency hotfixes need not run identical multi-hour suites as standard features**, yet emergency rules never license reckless quality cuts or hidden risks.

## 15. Evidence-Based Transparency Over Gut-Feel Percentages

Near deadlines, stakeholders need to know **which decisions are possible**, not "we're 95% done."

### 15.1. A Useful Status Update

> **Sprint Goal:** Learners enroll in free courses and get trustworthy confirmation.  
> **Done Increments:** Enrolled course list within agreed scope.  
> **Not Done:** End-to-end enrollment persistence; concurrent tests caught duplicate records.  
> **Risk:** Shipping as-is lets one learner hold multiple active enrollments.  
> **Action:** Developers focus on fixing and verifying data rules; secondary work paused.  
> **Decisions needed:** Confirm deferring secondary email; align operational fallback if safety isn't met before launch day.  
> **Next check:** Once integration/concurrency tests and reviews finish.

Avoid promising "definitely done tomorrow" while dependencies stay unverified. Forecasts should state **assumptions, uncertainty, and required conditions**.

### 15.2. Four Clear Status Labels

| Status | Accurate Interpretation |
| --- | --- |
| **Not started** | No implementation capacity consumed yet |
| **In progress / verifying** | Active work or code exists, DoD unmet |
| **Done** | Meets DoD and belongs to Increment |
| **Released** | Increment delivered to target users per release policy |

A Done item may stay unreleased; an in-progress item never flips to Done just because code merged. Crisp labels prevent Scrum Team–stakeholder misunderstandings.

### 15.3. Communicating Tough Calls Without Blame

Instead of: "QA hasn't finished testing so we're late."

Say: "We lack verified quality evidence for concurrent enrollment safety. Because this threatens data reliability, we cannot mark the flow Done yet. Developers are collaborating on the fix and will report verification results."

Quality is a **shared responsibility**. When QA, review, or environment queues stall, fix **workflow causes** rather than blaming individuals.

## 16. Forecasting Under Deadlines: Track Ability to Reach Done, Not Coding Speed

Estimates and forecasts always carry uncertainty. Sources include:

- PBIs proving bigger due to edge cases.
- Unavailable integration environments.
- Partner outages or contract shifts.
- Legacy records carrying unexpected anomalies.
- Absent approvers.
- Testing uncovering unclarified business rules.

**Completed story points or coding hours** never prove work will meet DoD by the deadline.

### 16.1. Conditional Forecasting Example

Day eight of a ten-day Sprint:

| Remaining Work for PBI A to Reach Done | Status | Condition |
| --- | --- | --- |
| Fix duplicate-enrollment bug | In progress | Needs aligned idempotency rule |
| Run concurrent dual-request test | Failing | Needs test environment and data |
| Review service and data changes | Pending | Qualified reviewer available |
| Verify full enrollment flow | Pending | Blocked by above steps |

From this table, the team can state **"risk of missing Done by deadline"** with concrete evidence. Never sum task hours assuming zero errors and seamless parallelism.

### 16.2. How Flow Data Helps

In Kanban or flow-enabled Scrum, inspect:

- **Throughput:** Items genuinely hitting Done per period.
- **Cycle Time:** Time from start to Done for finished items.
- **Work Item Age:** Age of in-flight items flagging stall risk.
- **WIP:** Open work creating queues.
- **Service Level Expectation (SLE):** Clear probabilistic completion expectation for comparable items.

SLE expresses a distribution expectation, **not a guarantee any single PBI finishes on date**. Being at 90% of SLE age never implies 90% finished. Data helps teams **spot risk and adapt**, never replacing concrete quality checks.

### 16.3. Don't Fabricate Precision Probabilities

Without solid data and models, avoid claiming "87% chance we finish Friday." Present **scenarios, assumptions, dependencies, and contingency plans**.

## 17. Decision Accountability Under Trade-Off Pressure

A Scrum Team holds **one Product Owner, one Scrum Master, and Developers**. Under deadline stress, clear accountabilities stop blame games and unauthorized calls.

| Decision | Appropriate Accountability |
| --- | --- |
| Order Product Backlog, maximize product value | **Product Owner** |
| Select Sprint Planning PBIs with Product Owner | **Developers** |
| Create and adapt the Sprint plan (How) | **Developers** |
| Collaborate toward Sprint Goal | **Entire Scrum Team** |
| Uphold Definition of Done quality | **Developers**, within whole Scrum Team accountability |
| Clarify/renegotiate scope as more is learned | **Developers collaborating with Product Owner** |
| Support Scrum adoption, remove impediments, improve effectiveness | **Scrum Master** |
| Cancel Sprint if Sprint Goal becomes obsolete | **Product Owner only** |
| Accept/adjust legal, contractual, or special safety obligations | **Appropriate organizational authorities**, never assumed from Scrum |

### 17.1. Product Owner Cannot "Sign Off Waiving DoD"

The Product Owner negotiates scope and value priority, yet cannot turn sub-standard work into an Increment through verbal sign-off. Organizational standards and legal mandates remain binding.

### 17.2. Scrum Master Does Not Force Ticket Closures

The Scrum Master fosters Scrum, self-management, and impediment removal. Policing who is "behind on tasks" or pressuring skipped tests to hit velocity violates the accountability completely.

### 17.3. Developers Propose Technical Trade-Offs

Developers pick architecture, split tasks, pair, test, and integrate. When choices affect value or scope, align with the Product Owner; when exceeding technical/safety authority, consult rightful owners. **Self-management is never self-exemption from quality.**

## 18. How Technical Debt Accumulates When Rushing to "Make Dates"

Not every shortcut is technical debt. Yet repeatedly skipping needed refactoring or letting unverified work pile up raises future change costs.

### 18.1. Separating "Technical Debt" From "Undone Work"

- **Undone work:** A PBI missing DoD criteria. Never declare it a finished Increment and slap a "technical debt" label on it to rationalize shortcuts.
- **Technical debt:** A conscious structural or technical choice carrying known future cost, while current work **still meets applicable quality standards**; logged and risk-managed in backlog.

Choosing a simple implementation easily refactored later can be a responsible trade-off if DoD and requirements hold. Skipping mandatory authorization checks is not.

### 18.2. Investing in Quality When the Backlog Is Full

1. State **concrete consequences** of the bottleneck or rigid structure.
2. Back it with evidence: recurring bugs, wait times, outages, rework costs.
3. Propose a **small improvement** with measurable goals.
4. Align with the Product Owner on backlog order and product risk.
5. Execute, verify, and adjust from results.

Questions like "Should we build a new test framework?" connect directly to pain: "Enrollment integration checks take days to run, keeping PBIs from Done at Sprint end."

### 18.3. No Universal "Reserve X% for Quality" Rule

Teams can agree to dedicate capacity to pipeline improvements or debt payoff, yet **Scrum mandates no fixed percentage**. Safety bars and DoD hold universally; extra improvement work prioritizes against real value and risk.

## 19. Common Misconceptions Under Deadline Pressure

**1. "Quality can drop mid-Sprint to save the Sprint Goal."** Scrum states quality does not decrease; adapt plans and negotiate scope responsibly instead.

**2. "Product Owner can waive DoD for a PBI."** Value acceptance never turns non-compliant work into an Increment.

**3. "Merged code means Done."** Merging is one step; all applicable DoD criteria must pass.

**4. "Green CI proves DoD is met."** Pipelines only run configured checks, potentially missing security, business rules, integration, or ops.

**5. "95% of tasks done means 95% of Sprint Goal achieved."** Tasks never directly measure user outcomes or goal attainment.

**6. "Test failing? Delete the test to hit the date."** Masking defects never improves quality.

**7. "Every edit must run identical tests."** Scale verification to risk, obligations, and DoD; avoid empty rituals.

**8. "Think about DoD only on the last day."** Completion standards shape slicing, design, testing, integration, and forecasts from the start.

**9. "Cutting scope means cutting security or error handling."** Deferring non-essential features differs completely from stripping safety on remaining features.

**10. "Sprint Backlog is a rigid PBI contract."** Scope clarifies and renegotiates with the Product Owner as learning grows; the Sprint Goal guides adjustments.

**11. "Undone PBIs auto-commit into next Sprint."** Product Backlog must be re-evaluated and selected afresh per priority and capacity.

**12. "Sprint Goal looks hard so Developers cancel the Sprint."** Only the Product Owner may cancel if the Sprint Goal becomes obsolete.

**13. "Small release for few users permits serious data bugs."** Narrow rollout never cancels safety and quality obligations.

**14. "Feature flags let unfinished code count as Done."** Flags control exposure; they never replace DoD.

**15. "Done always means deployed to production."** Increments can reach Done before release; distinguish the boundaries.

**16. "QA owns quality; Developers just code."** Developers share accountability for DoD-compliant Increments; testing is a collaborative capability.

**17. "Overtime is the best answer near deadlines."** Crunch never sustainably solves chronic over-commitment and bottlenecks.

**18. "Higher WIP maximizes utilization."** Review, testing, and integration queues swell; lower WIP speeds real finishing.

**19. "Velocity measures individual worth."** Velocity is not a Scrum requirement and never replaces quality, Increments, or outcomes.

**20. "Urgent hotfixes bypass all checks."** Emergencies follow risk-matched, authorized response—never zero controls.

**21. "DoD must never change."** DoD evolves to reflect new risks and bars, yet never drops mid-Sprint under deadline stress.

**22. "Missing a target launch date means Agile failed."** Planning lessons may apply, yet shipping unsafe software to protect a date often causes far worse harm.

**23. "Call unfinished work technical debt and mark Done."** Unmet DoD stays undone; debt labels never legitimize incomplete work.

**24. "Hide missing tests so stakeholders don't worry."** Transparency enables responsible, adaptive decisions.

## 20. Case Exercise: Launch Date Cannot Move?

A Scrum Team builds an online learning platform with **two workdays left** in the Sprint. The Product Owner spoke with business leads about launch day; business says "marketing schedule cannot move."

**Sprint Goal:** New learners can register for free courses and get trustworthy confirmation.

**Current status:**

| Item | Status | Issue |
| --- | --- | --- |
| A — Persist registration | Integration test red | Near-simultaneous requests create duplicates |
| B — Display confirmation | Fails DoD | Timeouts can show false success |
| C — Course list | Meets DoD | Usable within defined scope |
| D — Confirmation email | Not started | Unclear if mandatory per campaign policy |
| E — Campaign dashboard | Internal prototype | Lacks integration and tests |

**Pressure:** A manager proposes marking A/B "Conditionally Done", dropping concurrency tests, and deploying immediately since fixes can follow later.

### Questions

1. Why does "Conditionally Done" conflict with DoD?
2. Which plan adjustments can Developers **make proactively today**?
3. Which decisions require **Product Owner** or relevant organizational authorities?
4. Give two valid **scope cuts** and prerequisites before applying them.
5. If A/B fail DoD at Sprint end, how must status be reported and backlog updated?
6. Can C release independently? What must be checked before deciding?
7. If marketing dates stay fixed while registration remains unsafe, propose a responsible business/operational alternative.
8. Which signals would catch these issues earlier next Sprint?
9. How can the team strengthen DoD without turning it into deadline corner-cutting?
10. Draft a brief stakeholder update for business explaining outcomes and needed decisions.

### Suggested Answers

**Q1:** A/B carry severe bugs and fail agreed quality bars. Stamping "Conditionally Done" creates no Increment. If concurrency or error-state handling are required quality conditions, skipping them to hit dates is invalid.

**Q2:** Developers cut WIP, halt E, swarm on A and B, prioritize cross-system review/tests, ready test data, and verify account permissions. Update Sprint Backlog, expose blockers, and inspect Sprint Goal risk.

**Q3:** Product Owner aligns value, priority, and whether D/E can defer. If email D is a contractual obligation or legal/ops launch gate, consult rightful authorities—never waive standards unilaterally.

**Q4:** Defer **E** (not directly needed for learner registration). Defer **D** if in-app confirmation satisfies the Sprint Goal **and** D is non-mandatory. Both require proper accountability alignment; A/B still must meet DoD.

**Q5:** A/B are excluded from Done Increments and never presented as finished. Expose risks; items return to Product Backlog for inspection, refinement, and ordering. Never auto-lock them into next Sprint.

**Q6:** C can be a Done Increment if compliant with DoD, yet standalone release makes sense only when valuable and operationally sound. Check C's dependency on real registration data, permissions, and user confusion risk—never release just because "one PBI is green."

**Q7:** Propose delaying registration activation, updating marketing copy, opening course-preview pages first, or using a controlled interim signup mechanism **with proper design and approval**. Never invent unmanaged personal-data collection workarounds.

**Q8:** Track review/test queues, WIP, work item age, CI feedback latency, cycle time to DoD, flaky rate, and late integration bugs—always alongside product quality and user outcomes, never as personal KPIs.

**Q9:** Review DoD in Retrospective or fitting improvement sessions using bug/risk evidence, sharpen verification bars, and align across authorities and org standards. Never lower DoD to label broken work Done.

**Q10 — Illustrative Message:**

> "Course registration does not yet meet completion standards: testing uncovered duplicate-record creation and inaccurate success messages during service faults. The team is prioritizing fixing these two risks and cannot declare the feature Done or safely releasable. The course list meets standards yet cannot substitute for core registration. We need alignment on email priority, launch-day contingency options, and release conditions. Upcoming test outcomes will guide our next decision."

## 21. Quick Exercise: Designing a 15-Minute Alignment Chat

Use this structure in Daily Scrum or a brief alignment sync when a Sprint faces risk. This is a **practical guide**, not Scrum's mandatory three-question myth:

| Illustrative Minutes | Focus | Needed Outcome |
| --- | --- | --- |
| 0–3 | Inspect Sprint Goal and genuinely Done Increments | Align on what value exists vs. missing |
| 3–6 | Inspect non-DoD items and impediments | Pick top risk |
| 6–10 | Decide swarming and WIP reduction | Actions, pairs, verification steps |
| 10–13 | Flag scope/questions needing Product Owner clarity | Owner assigned to consult proper authority |
| 13–15 | Update Sprint Backlog and next checkpoint | Actionable plan for next day |

Deep technical debugging happens right after Daily Scrum among needed peers. If a severe safety flaw hits mid-afternoon, **never wait until next morning's Daily Scrum** to act.

### Short Working Agreement Template

> "We mark a PBI Done only upon meeting applicable Definition of Done. Under deadline risk, Developers refocus on the Sprint Goal, cut WIP, and swarm to finish a valuable slice. Scope changes align with the Product Owner; safety, security, and operational duties escalate to rightful owners. Failed checks stay transparent rather than deleted to pretty up progress. Incomplete work is reported honestly and re-evaluated in the Product Backlog."

## 22. Pre-"Done" Checklist Under Deadline Pressure

### Value and Scope

1. **Sprint Goal:** Is the shared desired outcome still clear?
2. **Scope:** Which features are vital versus negotiable?
3. **Slicing:** Is the slice slated for Done meaningfully usable, not isolated technical tasks?
4. **Priority:** Has the Product Owner aligned on major scope shifts?
5. **Constraints:** Have legal, contractual, data, and operational duties been verified?

### Quality of the Slice Claimed Done

6. **Acceptance criteria:** Are key behaviors and failure modes verified?
7. **DoD:** Are all applicable quality criteria satisfied, beyond "coded"?
8. **Integration:** Do components cooperate across required scope?
9. **Security:** Are access controls and data guarded per applicable standards?
10. **Data:** Are duplicate, loss, overwrite, or migration risks resolved?
11. **Testing:** Are signals trustworthy without masking red or flaky tests?
12. **Review:** Have needed peer/specialist approvals completed?
13. **Operations:** Are errors observable and handleable per requirements?
14. **Evidence:** Can we inspect real results instead of relying on "probably fine"?

### Planning and Reporting

15. **WIP:** Are we starting too much instead of finishing?
16. **Bottlenecks:** Are actions underway to clear review, test, environment, or dependency blocks?
17. **Forecast:** Are completion estimates paired with assumptions and uncertainty?
18. **Status distinction:** Are Done, undone, and released reported accurately?
19. **Release:** Are distinct release criteria evaluated?
20. **Contingency:** If quality isn't ready on time, do authorized fallback options exist?
21. **Accountability:** Avoid blaming individuals for systemic issues?
22. **Improvement:** Will the team inspect deadline pressure causes at Retrospective?

## 23. Summary: Flexible on Scope, Consistent on Quality

Holding DoD under deadline pressure never means clinging rigidly to an initial plan. What must stay protected is **the integrity of completed results**.

| Harmful Reaction | Responsible Adaptive Response |
| --- | --- |
| Mark Done while tests stay red | Expose unmet DoD and prioritize fixes |
| Skip authz or data checks to ship fast | Preserve mandatory quality criteria |
| Force full scope despite infeasibility | Negotiate scope; finish a smaller valuable Done slice |
| Open more work so everyone stays busy | Cut WIP; swarm nearly-Done work |
| Report % of tasks or story points | Report real Increments, risks, and next steps |
| Call feature "release-ready" upon merge | Separate Done, release criteria, and user exposure |
| Hide gaps to dodge tough talks | Share evidence and propose authorized decisions |
| Push testing into next Sprint | Integrate, review, and verify continuously per DoD |
| Treat missed dates as personal failure | Inspect estimates, WIP, dependencies, and flow to improve |

**Takeaway:** **Definition of Done is the quality floor of the Increment, not a switch to flip off near deadlines.** In Scrum, quality never drops during a Sprint; scope clarifies and renegotiates with the Product Owner as learning grows. Pairing thin user stories, value-ordered backlogs, CI, testing, refactoring, and WIP limits helps teams **finish less yet get it right**, surface risks early, and ship trustworthy Increments. Whenever work falls short of DoD, making that transparent and choosing the next responsible plan is what true adaptive, sustainable Agile looks like.
