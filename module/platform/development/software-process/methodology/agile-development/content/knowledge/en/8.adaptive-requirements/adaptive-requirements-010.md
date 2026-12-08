# Linking Requirements to Acceptance Criteria and Verification Evidence

A development team receives a user story: “As a learner, I want to save favorite courses so I can revisit them when needed.” A developer adds a heart button and moves the ticket to **Done**. A tester opens the page, clicks the button, sees the heart change color, and marks it “passed.” Yet when the learner logs back in, their favorites list is empty; another person even sees the previous account’s saved courses because data was scoped improperly.

The problem is not merely a missing test case. The team failed to connect **user need**, **required software behavior**, **conditions defining acceptance**, and **evidence sufficient to conclude those conditions are met**.

In Agile, requirements can be clarified and adjusted through feedback, yet completion standards must never stay vague. Linking requirements to acceptance criteria and verification evidence lets teams ship small product slices, test early, align on one understanding, and adapt solutions on solid footing.

This lesson belongs to the **Adaptive Requirements** chapter of **AGILE_DEVELOPMENT**. It applies user stories, the Product Backlog, Scrum, Kanban, XP engineering practices, and flow metrics to verify software behaves as required while continuing to learn whether it creates real user value.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **need/requirement**, **acceptance criteria**, **test scenarios**, **test results**, **Definition of Done**, and **real-world usage outcomes**.
2. Turn an ambiguous request into a user story or backlog item with context, scope, constraints, and observable acceptance criteria.
3. Design a chain linking user goals to requirements, criteria, verification methods, evidence, and next decisions.
4. Select risk-appropriate verification evidence: automated tests, manual checks, integration data, accessibility reviews, performance checks, and user feedback.
5. Diagnose why a “green” test still lacks sufficient evidence; record environment, build version, data, and test limitations cleanly.
6. Keep lightweight traceability current as the backlog evolves, preventing acceptance criteria and test suites from becoming stale artifacts.

## 1. Six Concepts Never to Conflate

| Concept | Core Question | Favorite Courses Example |
|---|---|---|
| **User need / problem** | What is the user trying to do and why? | Learner wants to quickly relocate interesting courses without re-searching from scratch |
| **Requirement / backlog item** | What capability or behavior must the product provide? | Allow learners to save and reopen a favorite courses list |
| **Acceptance criteria (AC)** | Which observable conditions must hold true to accept the requirement? | Saved courses remain visible after re-login; account data stays isolated |
| **Test / verification check** | What actions, data, and environment test those conditions? | Log in as account A, save course X, log out, log back in, inspect list |
| **Verification evidence** | What actual results show what passed, failed, and under what conditions? | Test execution output on a specific build, actual state, sanitized logs, defect links if any |
| **User outcome** | After using the product, what can users actually do better? | Learners find saved courses faster with fewer repeat searches |

An **acceptance criterion** states expected behavior; a **test** is how we check it; a **test result** is the output of one check. Writing a test case does not prove it ran. Passing a test does not automatically prove every risk is covered. Passing every acceptance criterion still does not guarantee users gain expected value.

### 1.1. “Verification” and “Validation” Relate Yet Differ

Throughout this lesson, two questions help separate them:

- **Verification:** *Did we build it right against agreed requirements and criteria?* Evidence comes from tests, inspections, artifact checks, or integrated environments.
- **Validation:** *Did what we built actually solve the right user problem?* Evidence comes from usability trials, behavioral observation, interviews, product analytics, and live feedback.

Different organizations and standards draw slightly different lines; what matters is knowing which question you are testing. Never cite API test results as proof that learners find courses faster.

### 1.2. Acceptance Criteria Differ from Definition of Done

**Acceptance criteria** are specific to one backlog item: which business conditions must this feature meet? **Definition of Done (DoD)** is the formal description of the state of the Increment when it meets quality measures required for the product in Scrum.

| Example | Story-Specific Acceptance Criterion | Shared Definition of Done |
|---|---|---|
| Save favorite courses | Saved courses persist after re-login | Code integrated, relevant tests pass, quality policies met |
| Reset password | Expired reset links cannot change passwords | Appropriate security checks run, zero open bugs violating agreed quality bar |
| Course filtering | Filter displays only matching courses | Accessibility and relevant quality requirements met |

Never turn a single story’s acceptance criterion into a product-wide mandate unless it fits every Increment. Conversely, all AC “passing” **is not enough to call an Increment Done** if DoD is violated—such as unintegrated code or unresolved mandatory security risks.

**Note in Scrum:** Only work meeting DoD counts toward an Increment. Sprint Review helps the Scrum Team and stakeholders inspect outcomes and adapt the Product Backlog; it is not a mandatory release-approval gate.

## 2. The Chain from Need to Decision

A pragmatic traceability path:

~~~mermaid
flowchart TD
    A["User need / goal"] --> B["Requirement or Product Backlog Item"]
    B --> C["Acceptance criteria"]
    C --> D["Test scenarios / checks"]
    D --> E["Evidence: actual observed results"]
    E --> F{"Enough grounds to accept?"}
    F -->|No| G["Fix bugs, clarify AC, or expand verification"]
    G --> C
    F -->|Sufficient per scope & DoD| H["Inspectable / usable Increment"]
    H --> I["Feedback and user outcomes"]
    I --> J["Keep, adjust, or reprioritize backlog"]
    J -.-> B
~~~

Each link answers a different question:

1. **Why?** Which user need and goal does this serve?
2. **What?** Which capability or behavior must the software provide?
3. **What counts as acceptable?** What boundaries, success cases, and failure cases are agreed?
4. **How do we verify?** What scenarios, data, and environments are needed?
5. **What did we observe?** Did actual results match expectations, and with what limitations?
6. **What is the next decision?** Accept, fix, explore further, expand rollout, or change solution?

Avoid building a heavy requirements-management system for every story. In small teams, links sit right inside the backlog item: description, AC, test links, and pipeline results. Products with strict compliance need finer structure and approvals. **Traceability depth should match product complexity, risk, and obligations.**

## 3. From Ambiguous Request to Discussable Backlog Item

### 3.1. Start with the Problem, Not Premature Solutions

A stakeholder says “Put a heart button on every course card.” Taking that literally may nail the icon while missing persistence or list viewing.

Ask:

- Who wants this capability? Unauthenticated visitors or enrolled learners?
- What task are they trying to finish? Save to compare, revisit, buy later, or share?
- Where do they struggle today? What initial evidence exists?
- Must data persist across one session or multiple logins?
- Is this data private per account?
- Are there device, accessibility, performance, or release-scope constraints?

A more discussable requirement:

> **As a** logged-in learner, **I want** to save courses to a favorites list and reopen it later, **so that** I can revisit courses I care about without searching from scratch.

A user story states user and purpose; it **is not a full specification**. Details still need clarification with people knowledgeable in business, engineering, testing, operations, and users where relevant.

### 3.2. Clarifying Scope and Assumptions

Before writing AC, align on:

| Item to Clarify | Illustrative Decision |
|---|---|
| Target users | Authenticated learners |
| First slice scope | Save, revisit, and unsave courses; list sharing excluded for now |
| Usage context | Supported web course listing and detail pages |
| Persistence | Saved per account and retained across logins |
| Hidden/deleted course policy | Must align how removed courses display or clear from list |
| Constraints | Never expose across accounts; keyboard-accessible controls |
| Open decision | Is real-time multi-device sync required in v1? |

The “open decision” row matters: if an unresolved choice strongly impacts design or testing, settle it before declaring the requirement ready. Low-risk details can continue refining during build.

### 3.3. Capturing Non-Functional Requirements and Constraints

Requirements cover more than buttons, APIs, and pages. They can include:

- **Security and privacy:** favorites belong strictly to the valid account.
- **Accessibility:** “saved/unsaved” state is perceivable and operable via keyboard and assistive tech.
- **Performance:** actions respond within agreed limits under defined load, devices, and networks.
- **Availability and reliability:** when persistence fails, UI never shows fake success.
- **Compatibility:** supports published target browsers and devices.
- **Data integrity:** repeated saves create no broken duplicates; unsaving affects no other accounts.

These can live in item AC, DoD, or shared policies depending on scope. What must be avoided is **leaving critical requirements unverified anywhere at all**.

## 4. Writing Observable Acceptance Criteria

Good acceptance criteria tell everyone what “right” looks like in product behavior. They need not prescribe code lines or internal technical designs.

### 4.1. Essential Characteristics

| Trait | Check Question | Example |
|---|---|---|
| **Clear** | Are vague terms like “fast,” “clean,” “stable” left undefined? | “List loads fast” needs measurement setup and target |
| **Observable / testable** | Can we set up a scenario and compare actual vs. expected? | After re-login, saved course X still appears |
| **Tied to need** | Does passing advance the user capability? | Saving lets users reopen later |
| **Bounded** | Are actors, states, data, and key preconditions specified? | User A cannot view User B’s list |
| **Covers meaningful exceptions** | What happens on network errors, bad inputs, special states? | Save failure displays clear error status |
| **Avoids needless solution lock-in** | Does it force arbitrary frameworks, DB schemas, or pixel offsets? | State save behavior rather than DB table names |
| **Maintainable** | When rules shift, can affected criteria and tests be located? | Short AC IDs with linked tests |

One AC can cover closely related conditions, yet bundling persistence, latency, error copy, and authorization into a single criterion makes pinpointing failures hard. Split distinct core behaviors while keeping total criteria manageable.

### 4.2. Example AC for a User Story

**User story US-FAV-01:** As a logged-in learner, I want to save favorite courses so I can revisit them when needed.

| ID | Illustrative Acceptance Criterion |
|---|---|
| **AC-01** | When a learner saves a valid course, saved status is clearly shown and the course appears in that account’s favorites list. |
| **AC-02** | After logging out and back in, saved courses remain accurately listed for that learner. |
| **AC-03** | Repeatedly saving the same course creates no duplicate entries for that course and account. |
| **AC-04** | Unsaving removes the course from that account’s list without deleting the underlying course. |
| **AC-05** | Account A cannot view or modify Account B’s favorites via UI or related APIs. |
| **AC-06** | If saving fails, UI does not keep a false “saved” state; user gets an understandable notice and safe retry path. |
| **AC-07** | Save/unsave actions and states are operable and perceivable by keyboard and assistive tech per product standards. |

These criteria are **hypothetical writing examples**. Real products must also confirm deleted-course rules, list size limits, multi-device behavior, privacy rules, and browser support.

### 4.3. Writing Given–When–Then Scenarios

With **Specification by Example / Behavior-Driven Development (BDD)**, domain experts, developers, and testers align on behavior using concrete examples before or during build.

~~~gherkin
Feature: Save favorite courses

  Scenario: Save and revisit after re-login
    Given learner A is logged in
    And course X exists and is visible
    When learner A saves course X
    And learner A logs out and logs back in
    Then course X appears in A's favorites list

  Scenario: Repeated save creates no duplicates
    Given learner A has already saved course X
    When learner A requests to save course X again
    Then A's favorites list contains only one entry for X

  Scenario: Two accounts keep separate data
    Given learner A has saved course X
    And learner B is a different account
    When learner B views their own favorites list
    Then course X does not appear merely because A saved it
    And learner B cannot alter A's saved records

  Scenario: Save fails
    Given learner A is viewing course X
    And the favorites storage service is temporarily unavailable
    When learner A attempts to save course X
    Then the UI does not confirm save success
    And learner A receives an appropriate error message
~~~

Plain phrasing keeps scenarios readable across environments; teams can write in whatever language matches their domain docs. Given/When/Then keywords structure communication; **only when backed by executable test code and actually run** do scenarios become automated verification evidence. Clean Gherkin prose alone never proves working software.

### 4.4. Do Not Use AC to Freeze Every UI Detail

A criterion like “red heart button 12px from the right edge” may fit if mandated by a locked brand spec; yet for “save to revisit,” visual layout often evolves during usability trials.

Separate:

- **Mandatory behavior:** user sees save state clearly, saved items survive re-login.
- **Business rules:** accounts cannot access each other’s data.
- **Adjustable design choices:** heart icon, bookmark icon, or “Save” button.

Separating these lets teams adapt UI copy or icons on feedback without triggering false “business requirement changes.”

## 5. Moving from AC to Verification Plan and Evidence

Teams must answer two separate questions: **“How will we verify it?”** and **“What did actual execution prove?”**

### 5.1. Linking Requirements, AC, Checks, and Evidence

| Link | Behavior / Risk to Check | Illustrative Check | Evidence to Retain |
|---|---|---|---|
| **US-FAV-01 → AC-01** | Saves and updates UI state | Check UI–API–data flow with account A and course X | Integration/E2E run output for build, post-action data state |
| **US-FAV-01 → AC-02** | Persists across login sessions | Log out, log in on fresh session, open list | Run output, build version, environment |
| **US-FAV-01 → AC-03** | Duplicate saves | Resubmit or click save repeatedly under defined conditions | Unique record count check, API and DB state |
| **US-FAV-01 → AC-04** | Unsave preserves catalog course | Unsave, reopen list, verify underlying course stays intact | Test output and system state |
| **US-FAV-01 → AC-05** | Unauthorized access | Use account B to query/alter A’s records | Negative authorization tests and policy-aligned denial responses |
| **US-FAV-01 → AC-06** | Service error causes fake success | Controlled fault injection on storage service | Scenario trace, UI state, error output, retry check |
| **US-FAV-01 → AC-07** | Keyboard/assistive-tech barrier | Check focus order, accessible names/states, supported screen readers | Accessibility audit notes, unresolved failures, test environment |

This table does not dictate a **one-test-per-AC** rule. One E2E check can yield evidence for multiple ACs; one high-risk AC may demand multiple checks across layers. Short IDs aid traceability; avoid minting hundreds of IDs when a simpler table stays clear.

### 5.2. Matching Evidence Depth to Risk

| Verification Form | Strongest For What Questions? | Common Limitations |
|---|---|---|
| **Unit tests** | Business logic, calculations, local edge cases | Does not prove integration flows or UX |
| **Contract / API tests** | Request/response shapes, auth checks, proper error codes | Misses UI behavior and live downstream quirks |
| **Integration tests** | Components wired to real DB or partner services in specific scenarios | Test environments can diverge from production conditions |
| **End-to-end tests** | Multi-component user journeys from input to outcome | Costly to maintain and prone to flakiness on unstable envs |
| **Exploratory / manual checks** | Unanticipated interactions, confusing copy, UX/visual bugs | Execution-dependent; log steps and results when risk is high |
| **Accessibility reviews** | Keyboard control, state announcements, assistive-tech flow | Automated scanners miss many real usability barriers |
| **Performance / security checks** | Load limits, authorization bypasses, critical safety rules | Needs realistic threat models and meaningful test loads |
| **Live usage observation** | Do users finish tasks smoothly and where do they snag? | Validates user value; never replaces technical verification |

Not every story needs every test type. Pick a **risk-based strategy**: what breaks worst if wrong, which layer catches it earliest, and what evidence gives enough confidence to decide.

### 5.3. What Makes Verification Evidence Trustworthy?

When auditability matters post-release, a bare “PASS” cell in a spreadsheet falls short. A solid verification record states:

1. **Criterion or risk checked:** AC ID, description, or link.
2. **Build/version tested:** commit hash, build number, artifact, or API version; summary reports can link back rather than repeating everything.
3. **Environment and setup:** local, staging, controlled production; config, device type, mocked vs. live dependencies.
4. **Key data and steps:** enough to reproduce, without storing real sensitive user data.
5. **Expected vs. observed:** actual result, measurements where relevant, pass/fail/skipped with reason.
6. **Timestamp and executor:** when it ran, which CI job or person checked it.
7. **Limitations and open issues:** uncovered cases, flaky tests, logged bugs, or duly approved exceptions.

Short illustrative record (hypothetical data):

~~~text
Backlog item: US-FAV-01
Acceptance criterion: AC-02 (persist list across re-login)
Test case: E2E-FAV-RELOGIN
Build: 4f9c2a1 (example)
Environment: staging, isolated seeded test DB
Data: learner-test-A, course-X, no real user data
Expected: X still appears in list after re-login
Observed: X appears once under account A
Result: PASS
Executed by: CI job / illustrative run 1842
Limitations: real-time two-device sync not yet tested
Evidence: link to run artifact, logs with sensitive fields masked
~~~

This is an **illustrative template**, not a log from a live run. Always point to actual verifiable evidence—never type “PASS” on assumption.

### 5.4. When a “Green” Test Still Lacks Sufficient Evidence

Classic failure modes:

- **Over-mocking:** tests verify a save function was called, never touching a real database in an integration environment.
- **Not checking observable outcome:** API returns HTTP 200 while data vanishes upon re-login.
- **Happy-path-only coverage:** skips duplicate saves, network failures, authorization, and bad data.
- **Unrepresentative environment:** demo ran on a superuser account or pre-baked data unlike real usage.
- **Skipped or flaky checks:** pipeline reports overall “green” while critical checks are skipped, quarantined, or flapping.
- **Stale evidence:** tests passed on an older commit before code or dependencies changed.
- **Missing usage outcome:** all ACs pass yet learners cannot locate the favorites list in the menu.

Instead of merely asking “how many tests passed?”, ask **“Are key ACs and risks backed by appropriate evidence on the target version and conditions?”**

## 6. Three Perspectives Clarify Requirements Before Coding

A quick discussion among people representing business, development, and testing routinely catches misunderstandings before they become defects.

Often called **Three Amigos**, it emphasizes three perspectives rather than forcing strictly three people or titles:

| Perspective | Contributing Questions |
|---|---|
| **Business / Product** | What do users need, why, which rules and exceptions matter, and what minimum creates value? |
| **Development / Engineering** | Is it feasible, which dependencies apply, and which data or technical risks need clarity? |
| **Testing / Quality** | How do we tell right from wrong, which edge cases get missed, and what repeatable evidence works? |

For high-risk requirements, invite security, accessibility, operations, legal, or user specialists. They spot conditions core feature teams might overlook.

### 6.1. Sample Conversation

> **Product:** “Once a user saves a course, they must find it again days later.”
>
> **Engineering:** “Do we save per account or browser? What if they log in across devices?”
>
> **Testing:** “What if saving fails after the icon changes color? Can Account B read Account A’s favorites?”
>
> **Product:** “Per-account storage is mandatory. Real-time cross-device sync can wait for later, but re-logging in must retain saved data.”
>
> **All:** “Let’s write AC for session persistence, failures, duplicates, and authorization. Verify integration and end-to-end flows before calling Done.”

Afterward, the team carries **far less ambiguity** and shared clarity. A brief chat avoids multiple bug-fix loops caused by silent conflicting assumptions.

### 6.2. Examples Expose Missing Rules

Saying “users can unsave” leaves open:

- If unsaved twice in a row, what status returns?
- Can users unsave a course deleted from the catalog?
- If two tabs edit the list simultaneously, how are state conflicts resolved?
- When offline, what does the UI display?
- Is there a cap on saved courses? If uncapped, are performance implications handled?

Not every question belongs in slice one’s AC. **Prioritize rules affecting behavior, safety, and verifiability**, and record open questions to revisit at the right time.

## 7. Verifying Non-Functional Requirements with Measurable Evidence

Phrases like “easy to use,” “fast,” and “secure” create an illusion of alignment yet resist confirmation without clear test conditions.

### 7.1. Performance: Must Have Measurement Context

Vague requirement: “The favorites list must load very fast.”

More testable phrasing:

> Under agreed test configuration, dataset, and load simulating target usage, 95th-percentile (p95) response time for the favorites list API stays within the threshold approved by the team and stakeholders.

To turn this into runnable AC/evidence, specify **numeric target**, **measurement method**, **start/stop boundaries**, **concurrency**, **dataset**, and **test system**. Never copy a generic number across products and call it an industry rule.

### 7.2. Security: Must Test Unauthorized Paths

Vague requirement: “User data must be secure.”

Illustrative criteria and checks:

- Users cannot read or alter another account’s favorites via API.
- Test using two logged-in accounts with distinct data; attempt unauthorized resource access per policy.
- Record responses, stored state, and audit logs cleanly without exposing tokens, passwords, or unneeded personal details in reports.

Passing a few authorization checks **does not prove full system security**. Verification depth must reflect actual threat models and security policies.

### 7.3. Accessibility: Must Be Observable

Vague requirement: “Support users with disabilities.”

Clarified:

- Keyboard users can tab to the save control, trigger save, and unsave without focus traps.
- Controls expose accessible names and states for assistive tech, e.g., “Saved to favorites” vs. “Not saved.”
- Perceivable announcements trigger when saving fails.
- Verify against the product’s committed accessibility standard on supported browsers, devices, and assistive tech.

Automated accessibility scanners catch a subset of issues, yet **never replace** real keyboard and assistive-tech testing.

### 7.4. Data Quality and Operability

For save, copy, or sync actions, inspect:

- Do retries cause duplicates or data loss?
- Does read/write consistency match policy?
- When dependent services fail, does the UI report truth rather than fake success?
- Can errors be observed and triaged without leaking sensitive data?

These criteria serve one straightforward user outcome: users **can trust what the product shows them**.

## 8. Evidence from TDD, BDD, and Continuous Testing

Practices linked to **Extreme Programming (XP)** verify requirements early, provided each technique’s role stays clear.

### 8.1. TDD Tests Logic in Tight Loops

In Test-Driven Development (TDD), developers follow **Red → Green → Refactor**: write a failing test for a small unbuilt behavior, make it pass, then improve structure while preserving behavior.

For example, “never add duplicate entries for the same course and account” can be verified before building the full UI. Tests guard against regressions during later edits.

However, passing unit tests do not prove:

- Persistence works across real databases or sessions.
- API enforces authorization properly.
- UI renders accurate state to users.
- The feature solves users’ course-discovery needs.

TDD supplies **technical evidence at an appropriate layer**, complementing integration and user testing where risk warrants.

### 8.2. BDD Aligns Understanding of Business Behavior

BDD / Specification by Example centers on discussing concrete behavioral examples before or during development. Those examples can become automated checks when wired with test code, though core value lies in **closing understanding gaps across roles**.

Automated Gherkin can still misrepresent business intent if step implementations are flawed. Inspect **specifications**, **step code**, and **product outcomes** together—never trust a scenario named “should be secure” without checking what the underlying code actually tests.

### 8.3. Continuous Integration and Fresh Build Evidence

When code integrates frequently, CI pipelines run relevant checks on every change, giving far faster feedback than waiting until Sprint end. A CI report can show:

- Which build/commit ran.
- Which AC-linked tests executed and their outcomes.
- Which tests were skipped or flaky.
- Which quality, static analysis, or security checks ran.

This beats claiming “we tested it.” Still, automated suites must stay updated with requirement shifts and reviewed for meaningful coverage. **A green pipeline never absolves teams from verifying behaviors and risks outside the pipeline.**

## 9. End-to-End Scenario: From Requirement to Verification Evidence

> **The scenario and all numbers below are hypothetical for learning**, not measurements from a real product or universal benchmarks.

An online learning platform receives feedback: learners keep re-searching for courses they want each time they return. A stakeholder proposes adding a “Save” button.

### 9.1. Step 1 — Clarify Desired Outcomes

The team aligns on the problem: logged-in learners want to bookmark and revisit courses of interest without scrolling large catalogs repeatedly.

- **Desired outcome:** learners relocate bookmarked courses more smoothly.
- **Expected output:** save, view, and unsave favorites.
- **Boundaries:** v1 supports web and logged-in accounts; sharing lists excluded.
- **Constraints:** strict account isolation; honest status on failures.
- **Post-release check:** time to reopen saved courses and learner feedback, not just save-button clicks.

### 9.2. Step 2 — Slice Thinly for End-to-End Execution

Instead of opening three siloed tickets (“frontend,” “backend,” “database”) and declaring parts done separately, the team picks a thin slice:

> Learner A saves a valid course, sees it in their personal list, and finds it again after logging back in later.

This slice touches UI, API, storage, and tests while delivering **usable behavior**. Advanced enhancements like course recommendations or instant multi-device sync wait in the backlog for prioritization.

### 9.3. Step 3 — Align AC and Verification Plan

Three perspectives discuss and prioritize essential criteria: save success, cross-session persistence, no duplicates, strict isolation, error display. Open debates get logged clearly.

The team chooses verification layers:

| AC | Pre- & Mid-Development Checks | Integration / Pre-Release Checks | Post-Release Usage Checks |
|---|---|---|---|
| AC-01 | Persistence logic, API response | UI–API–DB flow with test account | Do users notice saved state? |
| AC-02 | Account-scoped lookup rules | Log out/in across fresh session | List revisit rate, reported issues |
| AC-03 | Deduplication logic | Rapid repeat API calls & DB count | Monitor duplicate errors |
| AC-05 | Authorization rules | Cross-account read/write attempts | Policy-aligned security alerts |
| AC-06 | Error & retry logic | Simulated storage service outage | User feedback on save errors |

The team does not need to wait for every future enhancement before verifying basics. Yet if core ACs of slice one fail, never call it complete.

### 9.4. Step 4 — Collect Evidence and Catch Real Defects

Suppose the first test pass yields illustrative findings:

| AC | Observed Outcome | Conclusion | Action |
|---|---|---|---|
| AC-01 | Saves and displays immediately | PASS under test conditions | Store build evidence |
| AC-02 | Empty list after re-login | FAIL | Inspect session vs. account storage |
| AC-03 | Repeat save creates two records | FAIL | Fix deduplication, add regression test |
| AC-05 | B cannot read A’s data | PASS for tested paths | Check for other high-risk access paths |
| AC-06 | Service errors yet heart stays “saved” | FAIL | Fix UI state rollback and error notice |

Even though frontend looked “done,” the team cannot declare the backlog item meets AC or Increment meets DoD. Catching three bugs early is a **valuable verification win**, preventing live risk.

After fixes, re-run affected AC checks and relevant regression tests. Record PASS only from actual results on the new build—never mark status from hopeful guesses.

### 9.5. Step 5 — Confirm DoD and Present Evidence

Once ACs pass, verify shared DoD: integration, appropriate tests, security, quality, deployability, and needed doc updates. A summary might state:

> **Backlog item:** US-FAV-01 — Save favorite courses.  
> **Verified behaviors:** save, revisit, unsave, authorization, service failures, accessibility within agreed scope.  
> **Evidence:** test results tied to build and integration env, fixed and re-verified bugs, DoD check status.  
> **Limitations:** instant multi-device sync not tested as outside slice-one scope.  
> **Next step:** controlled rollout and gather feedback on finding saved courses.

This format is illustrative, not a live product report. In practice, evidence links must resolve to auditable test runs.

### 9.6. Step 6 — Separate Verification Success from Outcome Attainment

Suppose post-release, the software persists favorites cleanly per AC and DoD. Yet learners rarely reopen their favorites list because the entry sits inside a buried menu.

- **Verification:** save, read, and authorization behaviors passed within verified scope.
- **Validation:** the hypothesis “this feature helps learners relocate courses faster” is not yet fully confirmed.
- **Product decision:** observe real journeys, test making the favorites link more prominent, or re-examine whether saving courses is the core need.

**Never flip passing test results to fail just because outcomes lag.** Keep output quality distinct from usage effectiveness, then form new hypotheses or requirements when evidence calls for change.

## 10. Adapting Requirements While Preserving Traceability

Adaptive requirements do not mean bending “passing criteria” constantly so everything stays green. When new insights arrive, update criteria and evidence transparently.

### 10.1. When AC Change, What Must Be Reviewed?

Suppose live feedback shows learners need their favorites list synced immediately onto a second device after saving. Earlier AC only required surviving re-login. The team must:

1. Identify this as a new requirement, clarifying need and priority.
2. Discuss scenarios: acceptable sync lag, edit conflicts, offline devices, permissions.
3. Decide whether to update active item AC or open a new backlog item based on timing and scope.
4. Add or revise tests for sync behavior; prune stale tests that no longer match expectations.
5. Re-evaluate which existing evidence still covers which AC, and what must re-run.
6. Clarify impact on plans, DoD, risks, and current goals.

Never erase past bug history or old evidence just to polish reports. A brief change note lets peers understand **why** new criteria appeared.

### 10.2. Managing Change in Scrum

The Product Backlog updates as new information arrives; the Product Owner is accountable for managing and ordering it effectively. During a Sprint, Developers adapt execution plans toward the Sprint Goal; scope can be clarified or renegotiated with the Product Owner as learning grows, without threatening the Sprint Goal or silently lowering DoD.

Examples:

- **Clarifying an ambiguous AC** pre-implementation: normal refinement.
- **Finding a bug threatening the Sprint Goal:** Developers surface it transparently, adapt plans, and align with Product Owner if scope shifts.
- **New request unneeded for current Sprint Goal:** evaluate adding to Product Backlog by value rather than forcing it mid-Sprint.
- **Mandatory security requirement:** handle per risk severity and authority without waiting on meeting rituals if urgent action is required.

Scrum mandates no rigid “Definition of Ready.” Teams may align on what makes a backlog item clear enough to pull, without turning internal checklists into official Scrum rules or bureaucratic delay gates.

### 10.3. Managing Requirements in Kanban

Kanban teams can visualize workflow states such as:

~~~text
New requirement
    |
    v
Needs AC clarity --> Ready --> In Progress --> Verifying --> Meets Completion Policy
                       |            |              |
                       |            +-- Blocked ---+
                       +-- Pull rules / WIP limits
~~~

This is an illustrative workflow, not a mandatory Kanban board design. Teams need explicit policies:

- When does an item have enough detail to pull into work?
- When does verification evidence permit moving to complete?
- How are items with unclear AC or missing evidence flagged?
- Who helps resolve blockers and when does unblocking take priority?

WIP limits, work item age, and cycle time expose items stalling in clarification or verification. **Counting Done tickets** without trustworthy completion policies creates an illusion of progress.

### 10.4. Just-Enough Traceability Matrix

For typical requirements, a compact table suffices:

| Req ID | Value / Source | Related AC | Verification Evidence | Status | Next Action |
|---|---|---|---|---|---|
| US-FAV-01 | Learners need to revisit courses | AC-01…AC-07 | Test outputs by build and env | Illustrative: passed after bug fixes | Monitor live usage feedback |
| US-FAV-02 | Users need cross-device sync | Unclarified | None yet | Discovering | Interview and define sync expectations |

More important than column count is **being able to trace from a requirement change to affected criteria and checks**. Never manually copy data that existing tools already link reliably, as dual sources quickly drift.

## 11. When Is Evidence “Enough” to Decide?

No universal test count or coverage percentage guarantees correctness. **Sufficiency of evidence depends on risk and the decision at hand.**

For minor UI tweaks, checking core scenarios plus accessibility may suffice for a limited rollout. For payments, authorization, data migrations, or sensitive data, deeper verification, policy-compliant approvals, and rollback readiness are required.

### 11.1. Questions to Judge Evidence Quality

| Question | Good Sign | Sign to Re-examine |
|---|---|---|
| **Relevant?** | Evidence directly tests AC and risks | Tests only technical trivia failing to prove expected behavior |
| **Fresh & right version?** | Results from target build/release | Tests passed only on an older branch or build |
| **Reproducible?** | Data, setup, and expected outcome recorded | “I clicked it once and it worked” without context |
| **Representative?** | Env and scenarios reflect real risks | Tested only locally with mocks while integration risks exist |
| **Covers key cases?** | Happy path, failures, and unauthorized cases | Single happy-path check only |
| **Independent of desired answer?** | Tests inspect real behavior, not hardcoded stubs | Tests always pass because stubs return preset values |
| **Transparent limits?** | Unchecked areas and residual risks listed | Claims “fully tested” without detailing what ran |
| **Proper authority?** | Accountable owners receive facts needed to decide | Unauthorized skipping of mandatory controls |

### 11.2. Evidence Types That Cannot Substitute for One Another

- **Passing unit tests** never replace cross-account authorization checks at the real system boundary.
- **Screenshots** never prove data persists across a fresh login session.
- **High test coverage percentages** never guarantee critical scenarios were tested.
- **Users liking a prototype** never proves the integrated system works.
- **An Increment meeting DoD** never automatically proves task completion rates rose.
- **An upward outcome chart** never proves a specific change caused it when confounders exist.

Keep sharp lines between **proving behavior**, **proving quality**, **gathering feedback**, and **evaluating real-world value**.

### 11.3. Conditional Acceptance and Open Issues

Some organizations support conditional risk acceptance. If a check could not run due to missing test data, never mark it PASS. Mark **NOT RUN / BLOCKED** with reason, impact, and authorized decision owner.

If that condition is mandatory in Scrum’s DoD, the Increment **is not Done** until DoD is met. Someone giving “temporary verbal okay” does not alter verification facts or quality standards. Adjusting standards requires following team/org accountability rules—never quietly editing reports.

## 12. Ten-Step Practical Process for a Backlog Item

A short flow adaptable to complexity:

1. **Define need:** record who faces what problem and why work matters.
2. **State expected output:** pick a software behavior small enough to ship and verify.
3. **Clarify scope:** users, conditions, dependencies, open assumptions.
4. **Write AC:** describe success, failures, and key constraints in observable language.
5. **Cross-role discussion:** invite business, dev, testing, and relevant experts for examples and counterexamples.
6. **Plan verification path:** map which ACs need unit/API/integration/E2E/manual/accessibility/performance/security checks.
7. **Build and check slice-by-slice:** verify early rather than waiting for all layers to finish before integrating.
8. **Log evidence:** actual results, build, env, data, limits, bugs, and re-run status.
9. **Review AC and DoD:** distinguish passed ACs from missing quality standards; mark Done only when applicable bars pass.
10. **Learn from usage:** collect user feedback, inspect outcomes, update backlog/AC/tests on new hypotheses or needs.

### 12.1. Compact In-Ticket Template

~~~text
ID / NAME:
USER & PROBLEM:
DESIRED VALUE:

SCOPE:
  In this slice:
  Excluded / revisit later:

AC:
  AC-01:
  AC-02:
  AC-03:

RISKS / CONSTRAINTS:
  Security, data, accessibility, performance, dependencies...

VERIFICATION PLAN:
  AC-01 -> test / method / environment
  AC-02 -> test / method / environment
  AC-03 -> test / method / environment

POST-RUN EVIDENCE:
  Build / version:
  Actual outcome:
  PASS / FAIL / NOT RUN:
  Report / defect links:
  Verification limits:

DEFINITION OF DONE:
  Met / Not met and reason:

FEEDBACK / OUTCOME:
  Observed data:
  What cannot yet be concluded:

NEXT DECISION:
  Keep / fix / expand / stop / test further:
~~~

Not every line needs filling for small changes. Notes can live across tickets, test tables, or CI outputs as long as links trace cleanly. High-risk items need fuller fields and proper approvals.

## 13. Common Mistakes and Fixes

### Mistake 1: AC Merely Repeat the User Story

“As a learner, I want to save favorites” with AC “Learner can save favorites” clarifies nothing testable.

**Fix:** state what happens after saving, cross-session persistence, error handling, and access rules.

### Mistake 2: Criteria Use Unmeasurable Words

“Page loads fast, runs stably, friendly UI” offers zero test conditions.

**Fix:** specify context, targets, and evaluation approaches; qualitative judgments do not all need a single arbitrary number, yet still need clear evaluation criteria.

### Mistake 3: Writing AC Post-Coding to Rubber-Stamp Work

If criteria simply mirror whatever code happened to do, original user needs get missed.

**Fix:** discuss business examples before or early during build; when AC shift, log rationale and reconfirm with owners.

### Mistake 4: Counting Test Cases as Quality Proof

A hundred unexecuted test cases mean less than a handful of targeted checks with real run results when deciding.

**Fix:** track run status, build versions, conditions, and covered risks.

### Mistake 5: One Giant E2E Test Covering Everything

Overlong scripts are slow, brittle, and hard to diagnose when broken.

**Fix:** layer checks by behavior and risk; reserve E2E for flows proving whole-system integration.

### Mistake 6: Testing Only Happy Paths

Software shines on clean data yet breaks badly on retries, network drops, or unauthorized access.

**Fix:** add meaningful counterexamples and boundary cases; prioritize high-impact or likely failures.

### Mistake 7: AC Change While Tests Stay Frozen

Criteria now require cross-login persistence, yet tests still only check the heart icon color.

**Fix:** whenever requirements/AC change, audit linked tests, data, envs, and evidence needing re-runs.

### Mistake 8: Passing AC Auto-Marks Done

A feature can meet business behavior yet fail DoD security, regression, or integration bars.

**Fix:** inspect AC and DoD as complementary layers; mark Increment Done only when applicable standards hold.

### Mistake 9: Confusing Technical Acceptance with Product Success

Users can save courses cleanly yet never notice the list entry. Tests pass; outcomes fail.

**Fix:** observe real users and feedback post-verification; adjust the solution to fix the problem.

### Mistake 10: Demanding Heavy Traceability Matrices on Every Ticket

Teams burn hours copying info across spreadsheets, drifting out of sync and slowing feedback.

**Fix:** keep decision-useful links, reuse native tool links, and scale detail only where risk or compliance demands.

## 14. Applied Exercises

### Exercise A — Rewriting Acceptance Criteria

Requirement: “**As a user, I want to receive a notification once payment completes.**”

The team’s sole AC today: “System sends notifications fast and accurately.”

**Prompt:** Rewrite at least four testable ACs covering happy path, failed/pending transactions, duplicate events, and data protection. State fitting verification methods for each.

<details>
<summary>Suggested Answer</summary>

Example criteria: when a trusted status source confirms transaction success, the buyer sees accurate confirmation; when failed or pending, never send a false “paid” notice; duplicate events do not create extra orders or corrupt status; notifications omit sensitive payment data; if the notification service temporarily fails, payment state stays accurate with proper recovery handling. Verify via integration/contract tests, fault and idempotency checks, policy-aligned security review, and UI state inspection. “Fast” thresholds must be defined for real context before verification.

</details>

### Exercise B — Spotting Gaps in Evidence

A team submits evidence for AC “favorites list persists upon re-login”: a screenshot of a red heart and a unit test checking button color toggle. Both succeeded.

**Prompt:** Explain why this falls short. Propose two additional checks and what evidence fields must be stored.

<details>
<summary>Suggested Answer</summary>

The screenshot and unit test only verify UI state or local logic; they fail to verify per-account persistence across login sessions. Test UI–API–database with a test account, then log out/in and inspect the list. Add a second-account check to verify data isolation. Evidence must record AC, build, env, test data, expected/actual, pass/fail status, and verified limits.

</details>

### Exercise C — Identifying AC vs. DoD

Given these statements:

1. “Expired password-reset links no longer work.”
2. “Code is merged to main and relevant tests pass.”
3. “After resetting password, the user can log in with the new password.”
4. “Applicable product security requirements passed per shared process.”

**Prompt:** Identify which belong as AC of the password-reset user story, which fit shared DoD, and why both matter.

<details>
<summary>Suggested Answer</summary>

1 and 3 are AC describing specific password-reset behavior. 2 and 4 fit shared DoD if defined as product quality standards. Teams need AC to know what specific behavior works, and DoD to ensure the Increment satisfies overarching quality bars. A specific security scenario can appear in AC while also falling under DoD verification as appropriate.

</details>

### Exercise D — Classifying PASS, FAIL, NOT RUN

A CI report shows three lines:

- Re-login test: **PASS** on build A.
- Authorization test: **SKIPPED** due to missing test accounts.
- Storage error test: **FAIL** on build A.

Next day the team fixes the bug and prepares build B without running the new pipeline yet.

**Prompt:** Can they report “all ACs passed”? What must they do before concluding, and which limits must be noted?

<details>
<summary>Suggested Answer</summary>

No. Build A still has one failed and one skipped check; build A results also never validate build B. The team must unblock the authorization test, re-verify the storage error fix, run relevant and regression checks on build B, and verify applicable DoD criteria. Reports must preserve PASS/FAIL/NOT RUN distinctions and note unverified limits.

</details>

### Exercise E — Mid-Sprint Requirement Change

During a Sprint, users ask for instant favorites sync across two devices. Current Sprint Goal is “learners can save and find courses after logging back in.” A stakeholder asks to add multi-device sync to active AC right away.

**Prompt:** What must the team clarify? Who decides? When should active AC change vs. opening a new backlog item?

<details>
<summary>Suggested Answer</summary>

Clarify value, necessity for the Sprint Goal, data risks, sync latency, and dependencies. Developers assess technical, schedule, and DoD impacts; Product Owner weighs value/priority and negotiates scope as needed. If indispensable to the active goal and feasible, discuss updating criteria and plans. If an optional expansion, log as a Product Backlog Item for later ordering. Never silently expand scope while cutting DoD or jeopardizing the Sprint Goal.

</details>

### Exercise F — Tests Pass Yet Outcome Fails

The team has complete evidence that saving and revisiting favorites matches requirements. However, user observation shows learners still spend excessive time relocating courses because the list entry is hidden.

**Prompt:** Which conclusion is verification, and which is validation? Propose an adjustment hypothesis and verification plan.

<details>
<summary>Suggested Answer</summary>

Verification confirmed save and revisit behaviors match AC within tested scope. Validation showed the solution fails to help users relocate courses conveniently. Hypothesis: making a “Saved” entry more prominent will reduce course-finding time. Verify via task observation with target users and track completion/search time post controlled rollout, while keeping accessibility and authorization guardrails checked.

</details>

## 15. Self-Check Before Concluding a Requirement Is Complete

For each item, gather evidence or state clearly what remains unchecked:

1. Does the requirement clearly state **user, need, and scope**?
2. Can every key AC be tested in a scenario with clear pass/fail outcomes?
3. Have relevant error cases, bad inputs, unauthorized access, and duplicates been discussed?
4. Are non-functional needs and mandatory duties captured in verifiable AC/DoD/policies?
5. Do business, engineering, and testing share the same concrete behavioral examples?
6. Can you trace from AC to checks and actual run outputs?
7. Are test results tied to the **target build, environment, and setup**?
8. Are skipped, flaky, failed checks, or unverified conditions reported honestly?
9. Is evidence free of unnecessary sensitive data or PII?
10. Are passed AC and passed shared DoD clearly separated?
11. When requirements changed, were linked tests and evidence reviewed?
12. Once technical bars pass, is there a feedback loop to check real user outcomes?
13. Does evidence drive a clear next decision rather than just flipping ticket status?

Teams answering these with concrete examples cut phantom progress and baseless debates. Not every question demands a new form; what matters is **having the facts on hand to verify and decide**.

## 16. Takeaways

- **Requirements state what to achieve; acceptance criteria define conditions proving behavior is right; verification evidence shows actual observed results.** All three must connect.
- **User stories start conversation**, not full specifications. Clarify scope, business rules, failure paths, and key constraints.
- **Acceptance criteria and Definition of Done complement each other.** A Scrum Increment is Done only when applicable DoD standards hold, even if individual ACs pass.
- **Never treat test cases, green checkmarks, or demo screenshots as unconditional proof.** Know what ran, on which version, in what environment, and what gaps remain.
- **Verifying requirements differs from validating user value.** A feature can work as built without solving the problem; real feedback guides adaptation.
- **Requirements adapt, yet completion standards must never bend arbitrarily.** When changing, update criteria, checks, evidence, and backlog decisions transparently.
- **Scrum, Kanban, and XP all power feedback loops:** clarifying value, focusing Increments, managing flow, and generating fast, reliable technical evidence.

Before marking an item complete, ask: **“Who can do what thanks to this requirement? Which conditions must hold? What evidence did we observe on which version? And what next feedback could shift our decision?”** Clear answers help teams deliver incrementally, adapt fast, and sustain quality.

## Orientation References

- [Manifesto for Agile Software Development — Principles](https://agilemanifesto.org/principles.html): delivering working software, collaboration, and welcoming change.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): Product Backlog, Sprint Goal, Increment, Definition of Done, and empiricism in Scrum.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/): expressing behavioral examples with Given/When/Then.
- [Agile Alliance — Acceptance Criteria](https://agilealliance.org/glossary/acceptance-criteria/): concept and usage of acceptance criteria in Agile development.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): workflow policies, WIP management, and flow metrics.
