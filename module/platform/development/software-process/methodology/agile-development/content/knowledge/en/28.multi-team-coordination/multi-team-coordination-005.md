# Frequent Integration with Shared Quality Criteria

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **multiple teams finishing their own parts does not mean the product has an integrated, usable Increment**, and distinguish between merge, integration, deployment, and release.
2. Organize **frequent integration** with small changes, API contracts, automated testing, and fast feedback mechanisms.
3. Distinguish between **Acceptance Criteria, Definition of Done (DoD), integration policy, and release criteria**; apply a shared DoD when multiple Scrum Teams work on the same product.
4. Identify cross-team dependencies across business rules, APIs, schemas, authentication, environments, decision rights, and operations.
5. Apply risk-appropriate practices for **Continuous Integration, contract testing, integration testing, critical end-to-end testing, backward compatibility, migrations, and feature flags**.
6. Measure **work item age, cycle time, blocked time, integration defects, rework, and pipeline health** to improve the whole system rather than rank individuals.
7. Practice building a multi-team integration plan with clear **Done evidence, ownership, and safety guardrails**.

## 1. When Every Team Reports “Done” Yet Users Still Cannot Use It

An online learning platform is building a **“Resume Learning”** feature with three teams:

- **Learner Experience Team:** Builds the button and journey to reopen a lesson.
- **Learning Progress Team:** Builds the API to read/write progress and process data.
- **Identity & Permissions Team:** Authenticates accounts and verifies course entitlements.

At the end of the Sprint, all three teams have many “Done” tickets. However, when combined:

- The UI expects different data fields than the API response.
- The API trusts an account ID sent by the client instead of the authenticated identity.
- Two devices saving progress close together cause results to be overwritten backward.
- The test environment lacks the proper session configuration.
- Nobody has run the entire lesson-opening flow with real learner permissions.

**Locally completed pieces do not automatically create a complete product capability**. Users need UI, data, permissions, and error states to work together.

> **Quality multi-team coordination is not about keeping every team busy, but about enabling the product to produce integrated, usable, and valuable parts frequently.**

In Agile, incremental delivery and early feedback are only meaningful when the delivered part is **actually verifiable across the necessary boundaries**. If teams wait until the end of the quarter to integrate, they hold uncertainty for too long.

## 2. What Does Frequent Integration Actually Mean?

**Frequent integration** means bringing small changes into a coordinated state with the existing product, verifying related contracts and behaviors, getting feedback while deviations are still small, and fixing them before they accumulate.

**Continuous Integration (CI)** is the technical practice closest to this goal: merging changes frequently into a shared codebase and automatically building/testing. However, **a green pipeline does not prove all cross-team behaviors are correct** if the pipeline lacks the necessary tests.

### Distinguishing Easily Confused States

| State | What Has Happened? | What Cannot Be Inferred |
| --- | --- | --- |
| **Code merged** | Changes entered the integration codebase | API and UI are compatible or tests are sufficient |
| **Green build** | Code compiles/packages in the test configuration | Permissions, business rules, or data are safe |
| **Behavioral integration** | Required components work together in tested scenarios | All risks and user needs are covered |
| **Increment meets DoD** | Usable product part meeting shared quality standards | Already released to users |
| **Deployed** | Artifact delivered to target environment | Feature is enabled for users or achieved its outcome |
| **Released** | Product capability made available to target users per policy | Users definitely receive the desired result |

A request returning HTTP 200 does not prove a learner **opened the right lesson they still have permission for**. Technical evidence must be linked to product behavior.

### Integration Is Not Only the “Integration” Team’s Job

A platform team may own CI tools and environments. However, if all teams hand code off to another team responsible for “assembling” it at the end of a cycle, the bottleneck simply becomes **a new queue**.

Feature teams still must coordinate on contracts, quality, and verification responsibilities. One person does not need to do everything, but **there must be no accountability gap** where components meet.

## 3. Why Early Integration Matters

| Risk of Late Integration | Risk Reduction with Early Integration | Evidence to Watch |
| --- | --- | --- |
| Contract mismatch between UI and API | Check schemas, error states, and semantics before writing too much code | Contract tests, client–provider checks |
| Multiple branches diverging from shared codebase | Integrate small changes, detect conflicts early | Branch age, build recovery time |
| Incompatible data schemas | Test multiple versions and phased migrations | Old–new tests, reconciliation, and recovery capability |
| Permissions not enforced at the API | Test real boundaries alongside the identity mechanism | Integration/security tests |
| Many defects found only at Sprint end | Test feedback while changes are still small | Late-found defects, rework, blocked time |
| Environments only run individual services | Create integration flows and check config data frequently | Cross-team tests, defect reproducibility |
| Teams optimize individual ticket counts | Verify actually usable product slices | Increment meeting DoD, task success |

**Early integration does not automatically fix a wrong requirement.** If teams understand “most recent lesson” differently, good integration can still produce a technical solution that is right according to wrong assumptions. **Value and business rules** must be clarified alongside integration.

## 4. Multi-Team Scrum: One Product Needs One Meaning of “Done”

In Scrum, if multiple Scrum Teams work together on **one product**, the teams focus on that product and share **a Product Goal, a Product Backlog, and a Product Owner**. They must **mutually define and adhere to one Definition of Done**.

**Definition of Done (DoD)** is a formal description of the state of the Increment when it meets the quality measures required for the product.

### Key Principles

- If an organization has a DoD standard, Scrum Teams must adhere to it as a **minimum**. If not, Scrum Teams must define a DoD appropriate for the product.
- Multiple Scrum Teams working together on one product must share a **common DoD** so their work combines into an Increment.
- A Product Backlog Item that does not meet the DoD **cannot be considered part of a completed Increment**.
- Multiple **Increments** may be created within a Sprint; each Increment adds to the product and must be verified so all work together.
- Sprint Review is not a mandatory release gate; an Increment meeting the DoD can be delivered before the Sprint ends if relevant conditions are met.

### Why Avoid an “Integration Sprint” at the End?

If earlier Sprints only produce unusable code, calling them “Done” does not reflect the true state of the Increment. Teams need to revisit slicing, dependencies, testing, and integration policies so there is **usable product software throughout development**.

Not every large feature finishes in one Sprint; it can be split into small slices that are truly usable and meet the DoD, or incomplete parts can be kept transparent.

### When Not Using Full Scrum

A flow-first Kanban team still needs a **shared Done policy and quality standard** for the same product/contract, even without Scrum commitment terminology. Frequent integration does not require Sprints, but it always requires knowing **when software is truly ready**.

## 5. Acceptance Criteria, DoD, Integration Policy, and Release Criteria

These concepts support one another but are not interchangeable:

| Concept | Scope | “Resume Learning” Example |
| --- | --- | --- |
| **Acceptance Criteria (AC)** | Behavior of a specific item | If entitlement for the latest course expired, unauthorized opening is denied |
| **Definition of Done** | Shared quality of the Increment | Integrated, relevant data tests/controls pass, no product standard violations |
| **Integration policy** | Technical and coordination conditions when merging into the shared line | Contract tests, CI checks, and policy reviews pass |
| **Release criteria** | Conditions for deployment/rollout to users | Migrations, monitoring, recovery, and required approvals are ready |
| **Product Goal/outcome** | User or organizational result pursued | Learners continue seamlessly, never lose progress, never view wrong account data |

### Two Scenarios

**Scenario A:** The UI demos well and the API returns a lesson, but the permission integration test fails. This Increment cannot be called DoD-compliant if permissions are mandatory; completing local code does not replace quality.

**Scenario B:** The Increment meets the DoD, but the scheduled data migration or policy release approval has not arrived. It can be **Done but not yet released**. DoD should not be conflated with every business decision about release dates.

## 6. Designing a Verifiable Shared DoD

A good DoD states **the required state and quality**, not just formal motions.

### Illustrative DoD for a Learning Product

| Quality Area | Applicable Criteria When Relevant | Potential Evidence |
| --- | --- | --- |
| **Business** | Meets AC, including critical exceptions | Confirmed acceptance tests and examples |
| **Integration** | Changes work with existing Increments and supported contracts | Contract/integration tests, build |
| **Security** | No unauthorized access; identity from authoritative auth source | Risk-appropriate security review/tests |
| **Data** | Retries, concurrency, and migrations do not corrupt data where relevant | Transaction/reconciliation tests |
| **Technical** | Mandatory automated checks and reviews pass without hiding critical errors | CI, test reports, PRs |
| **Operations** | Observability and incident response readiness when changes require it | Telemetry, runbooks, smoke tests |
| **Maintainability** | Reusable decisions are appropriately communicated | Meaningful tests, brief decision docs |

**This is an example DoD, not a mandatory template from the Scrum Guide.** Teams must select quality standards based on the product, organization, obligations, and real risks. “When relevant” must not be used to skip mandatory checks.

### A Shared DoD Does Not Force Every Team to Work Identically

The UI team may check accessibility and interface behavior; the API team checks contracts and data; the identity team checks authorization. **Different techniques still contribute to the same Increment state**.

Avoid two extremes:

- **“Each team has its own Done”** destroys the ability to combine work into an Increment.
- **“Every team must run identical procedures”** creates overhead without improving relevant risks.

For example, a criterion like “migration verified when schema changes” does not force a text-label change story to rehearse a migration.

## 7. Slicing by Value Instead of Only by Technology Layer

Pure component-based assignment easily creates multiple queues:

~~~text
UI builds all screens -> API finishes all endpoints ->
Identity adds permissions -> Integration testing at the end -> Release
~~~

Another approach is choosing **small slices cutting across necessary parts**:

1. An authenticated account sees the appropriate entry point.
2. The account can only open the most recent lesson **with valid entitlement**.
3. When no valid data exists, the app displays the proper state.
4. When the API errors or saving progress fails, no false success state is shown.

### Comparison

| Component-Oriented Slicing | Integration-Oriented Slicing |
| --- | --- |
| UI finishes first then waits for API | Agree on small contract between UI and API early |
| Backend delivers many endpoints in one batch | Each critical endpoint is verified with its consumer |
| Access control added right before release | Permission checks travel with every slice |
| End-to-end testing after all teams finish | Early verification of a small but usable path |
| Optimizes Done ticket count per team | Prioritizes Increment meeting DoD and user feedback |

Not all dependencies can disappear. Slices must preserve data boundaries, contracts, specialist authority, and safety. **Splitting small does not mean splitting into unusable code fragments and calling them Done**.

## 8. Dependency Maps and Decision Rights

Some delays happen because a question **has no authorized owner to answer it**, not just a shortage of programmers.

~~~mermaid
flowchart LR
    U["Learner"] --> UI["Experience Team: UI"]
    UI --> API["Progress Team: API"]
    API --> ID["Identity Team: auth/session"]
    API --> DATA["Progress Store"]
    UI --> OBS["Usage Signals"]
    API --> OPS["Operations & Monitoring"]
    ID --> OPS
    DATA --> OPS
~~~

This is an **illustrative dependency diagram**; real systems do not have to have these exact services or call paths.

### Decision Table

| Question | Responsible Decision-Maker by Context | Who to Consult |
| --- | --- | --- |
| What does “most recent lesson” mean? | Product authority, e.g., Product Owner | Developers, testers, user researchers |
| What does the API return when no valid lesson exists? | API team coordinating with business decision-maker | UI, testers, contract owner |
| What if course access was just revoked? | Policy/security authority with delivery teams | UI, API, operations |
| How long are old clients still supported? | Product/contract owner | Mobile, API, operations |
| Who maintains the integration environment? | Platform unit or designated technical owner | Consuming teams |
| When is the Increment Done? | Scrum Teams on the same product define and follow a shared DoD | Relevant quality/security/ops specialists |
| Who halts rollout during an incident? | Empowered role per response policy | Related service teams |

Not every question must go through an architect, Scrum Master, or Product Owner. **Right decision rights, right people, right time** reduces queues while preserving accountability.

## 9. A Realistic Cadence for Frequent Integration

There is no mandatory threshold like “every developer must merge N times/day” in Scrum or Agile. Frequency should suffice to **limit large batches and detect mismatches early**, matching tooling reliability and product risk.

### Cycle from Intent to Increment

1. **Before heavy coding:** Lock down business examples, contracts, permissions, and key error cases.
2. **Design small changes:** Pick slices testable early, considering old–new compatibility.
3. **Fast checks at source:** Unit tests, static checks, appropriate code review.
4. **Integrate into shared codebase:** Run CI and relevant contract tests.
5. **Multi-component verification:** Auth/API/DB/cache, client versions, a few key end-to-end journeys.
6. **Confirm DoD:** Sufficient quality evidence for a usable Increment.
7. **Deploy/release if eligible:** Per risk plan and decision rights; observe feedback.

### Feedback Loop Diagram

~~~mermaid
flowchart TD
    A["AC + contract + risks"] --> B["Small change and tests"]
    B --> C["CI: build/fast checks"]
    C --> D{"Pass?"}
    D -- "No" --> B
    D -- "Yes" --> E["Merge per policy"]
    E --> F["Contract + integration tests"]
    F --> G{"Work together?"}
    G -- "No" --> H["Investigate and fix together"]
    H --> B
    G -- "Yes" --> I["Verify DoD"]
    I --> J["Usable Increment"]
    J --> K["Release when eligible"]
    K --> L["Product and operational feedback"]
    L --> A
~~~

The diagram does not mandate every test runs strictly once in sequence. Contract tests can run before merge and many checks in parallel; the goal is **fast, reliable feedback at the right risk boundaries**.

## 10. CI Pipelines: From Green Lights to Reliable Evidence

| Check Layer | Objective | Cannot Replace |
| --- | --- | --- |
| **Format/lint/static checks** | Catch simple issues, code consistency | Understanding behavior and data risk |
| **Unit tests** | Verify small rules, edge cases | Real Auth/API/DB |
| **Build/package** | Compile and package | Verifying users operate it properly |
| **Contract tests** | Provider–consumer agree on request/response/enum/error | Full integration and real data |
| **Integration tests** | Interaction across service/DB/cache boundaries | Every user journey and every risk |
| **Selected E2E tests** | Critical flows through the product | Unit tests for every case |
| **Security/data checks** | Preserve authorization, secrets, and relevant data integrity | Other policy/review obligations if applicable |
| **Deployment verification** | Appropriate smoke tests, health, migrations, and telemetry | Concluding long-term outcome achievement |

### Conceptual Pipeline

~~~yaml
# Conceptual illustration, not runnable CI syntax.
on_small_change:
  - build_and_lint
  - unit_tests
  - changed_contract_tests
  - relevant_security_checks
before_merge:
  - required_review
  - required_checks_green
after_integration:
  - integration_tests_on_representative_environment
  - selected_end_to_end_tests
before_release:
  - verify_definition_of_done
  - verify_migration_and_recovery_plan_when_needed
  - verify_observability_and_release_policy
~~~

### When the Pipeline Goes Red

Do not just rerun until it turns green. Teams must:

- Distinguish **product bugs, contract mismatches, environment issues, flaky tests, or configuration errors**.
- Record coordinators and risk levels per policy.
- Fix small changes while scope is still easy to isolate.
- If a flaky test must be temporarily quarantined, record the reason, alternative verification if needed, owner, and fix deadline; **never treat a skipped critical test as passing quality**.

**A green pipeline is only as valuable as the accuracy of the checks being run.**

## 11. Branching Strategy: Shrinking Batch Size

Branches living for weeks can accumulate API and data drift. At merge time, resolving large conflicts and finding bugs usually becomes harder.

| Approach | Helpful When | Guardrails Needed |
| --- | --- | --- |
| **Short-lived branches, focused PRs** | Wanting fast reviews and frequent integration | CI and reviewers have capacity to keep up |
| **Trunk-based development** | Wanting minimal branch drift and frequent integration feedback | Reliable tests, fixing broken main, techniques for unfinished work |
| **Branch by abstraction** | Large implementation change while keeping a stable interface | Old–new paths working during transition |
| **Feature flag** | Decoupling code deployment from feature activation | Testing critical states, toggle permissions, cleanup |
| **Long-lived branch for special constraints** | Specific technical or governance reasons | Sync plan, testing, and integration before large batches |

Scrum does not mandate trunk-based development or a specific branching strategy. The more broadly applicable principle is **small changes, minimal distance from the shared codebase, and early feedback**.

### Feature Flags Do Not Equal “DoD Exemption”

Flags can hide unannounced capabilities, but they do not prove **code is safe or the Increment meets the DoD**. Supported configurations must be tested, especially permission and data boundaries. A UI flag cannot replace server-side authorization.

## 12. API Contracts: Shared Interfaces Carrying Business Semantics

An **API contract** is not just field names. It also covers requests, responses, error states, permissions, optional fields, time semantics, versions, and compatibility policies.

### Illustrative Contract Example

~~~text
GET /v1/me/resume-lesson
Authorization: valid system access session

200 OK:
{
  "courseId": "course-x",
  "lessonId": "lesson-4",
  "progressVersion": 17
}

204 No Content:
  No valid lesson per business rules.

401 Unauthorized:
  Missing valid session.

503 Service Unavailable:
  Unable to check/read data per policy.
~~~

**This is a hypothetical contract for learning purposes.** Endpoint names, HTTP codes, and empty-state representations must be agreed upon by authorized teams in a real product.

### Questions to Clarify

1. Is “most recent” by client time or server-confirmed time?
2. If timestamps match, is there a tie-break rule?
3. If course access was just revoked, what should the result be?
4. If permissions cannot be verified, is that confused with “no progress”?
5. If the API times out, can the client retry safely?
6. Do old clients understand unknown fields or new enum values?
7. Can multiple tenants or accounts share one device?
8. Do providers and consumers run contract tests against **supported versions**?

### Why Mocks Alone Are Not Enough

The UI might always mock responses using `"lessonId"`, while the real provider returns `"lesson_id"`. Each team’s isolated tests remain green. **Provider-verified contract tests and integration tests across real boundaries** have a chance to catch differences early.

Mocks remain useful for fast feedback and simulating errors, but they do not replace evidence from a contract both sides actually adhere to.

## 13. Managing Backward-Compatible Contract Changes

**Backward compatibility** means new changes continue serving older consumer versions **currently supported by policy**. Not every version must be supported forever.

| Change | Risk | Approach |
| --- | --- | --- |
| Add optional field | May be compatible if clients ignore unknown fields | Check strict parsers and old consumers |
| Rename required field | Breaking risk | Dual-field transition or proper versioning |
| Change number type to string | Can break parsing | Test data and contracts on both sides |
| Change field meaning while keeping name | Business logic breaks even if JSON is valid | Check behavioral examples and semantic contracts |
| Add enum value | Depends on unknown-value handling | Define safe fallback |
| Change error codes/empty state | Can make UI display wrong info | Test error cases and old clients |
| Add authentication requirement | Needed for security but can impact consumers | Proper transition roadmap and approvals |

### Transition Process

1. List supported consumers and versions, including mobile/partners.
2. Align on semantic changes, exceptions, permissions, and cutover timing.
3. Make compatible changes when feasible.
4. Run contract tests with the provider and supported consumers.
5. Observe relevant usage/versions to confirm migration has occurred.
6. Remove the old path only when conditions are met and the proper decision-maker approves.

If full compatibility is impossible, a plan for **versioning, release coordination, communication, and recovery measures** is required. A change cannot be assumed safe just because the API owner merged it.

## 14. Data Schemas: Incremental Integration, Not Gambling on Rollback

Schema changes can break both old and new code versions, especially when teams deploy at different times.

### Expand – Migrate – Contract Strategy

1. **Expand:** Add new structures while still-supported versions keep working. Maintain old read/write paths where needed under control.
2. **Migrate:** Transition or reconcile data incrementally; measure errors, check compatibility, and handle anomalous records.
3. **Contract:** Remove old structures only after consumers have switched, data is confirmed, and proper approval is given.

### Example

The progress-saving API wants to add a `"progressVersion"` number to prevent stale updates from overwriting newer data. While old clients do not yet send a version:

- Define business rules for handling old clients; do not assume last-write-wins is always right.
- Add intermediate schema and behavior per the chosen compatibility strategy.
- Test reads/writes with old–new clients and retry/concurrency scenarios.
- Migrate data with verification and log anomalies.
- Remove the old path only when support obligations end.

### Mandatory Risk Guardrails

- Have appropriate **backups, recovery tests, and reconciliation plans**.
- Do not let migrations expose or lose personal data.
- Do not assume code rollback undoes all data changes.
- Do not use real production data in test environments outside policy and authorization.

This is a **reference strategy**, not instructions for running migration commands on a real product. Decisions depend on data store types, architecture, and obligations.

## 15. Cross-Boundary Security: Where “Every Team Tested” Can Still Fail

Three dangerous scenarios:

1. UI sends a user-editable account ID; the API trusts it instead of the authenticated identity.
2. The progress service returns data for an expired course assuming “the UI team will hide the button.”
3. A slow response for account A arrives after B logs in on the same device and writes into B’s cache.

### Safe Verification Matrix

| Boundary | What to Protect | Appropriate Evidence |
| --- | --- | --- |
| UI ↔ API | Never trust UI for server-side authorization | Call API directly with another account |
| API ↔ Identity | Consistent meaning of identity/session/permissions | Test expired access, account switch, session expiry |
| API ↔ DB/cache | Never mix account or tenant data | Test cache isolation, retries, concurrency |
| Deployment ↔ ops | Do not leak tokens/secrets in logs; have incident signals | Check telemetry and runbooks per policy |

**Teams must not accept severe data risks just to hit a release date.** Security/quality authorities must be involved when policy requires it; AC and DoD must protect non-negotiable rules.

If permissions cannot be verified, the safe behavior **is not assuming the user is allowed to see data**. Response handling must be aligned so the UI does not turn a service error into “never studied before.”

## 16. Multi-Layered Testing for Cross-Team Behavior

A testing strategy should route **mismatches to where they can be caught early**. Avoid pushing every case into a giant, slow end-to-end suite, and avoid running only unit tests because they pass easily.

### Risk-to-Evidence Matrix

| Risk | Early Feedback | Real Boundary Check | End-to-End or Post-Release |
| --- | --- | --- | --- |
| Wrong most recent lesson chosen | Unit test time/permission rules | API + conditional test data | Open right lesson from homepage |
| API field/error code mismatch | Schema/contract check | Provider–consumer contract test | Smoke test relevant client versions |
| Reading another account’s data | Unit test filtering logic | Auth/API/cache security tests | A logs out → B logs in and accesses directly |
| Duplicate or backward progress saves | Unit test idempotency/version rules | DB + retry/concurrency integration test | Multi-device operations if needed |
| Partner API timeout | Unit test error-state handling | Timeout/fallback integration test | UI does not falsely report “no data” |
| Unusable button | Semantics, accessibility tests | UI connected to real contract | Usability test with appropriate user group |
| Migration breaks old clients | Data/schema tests | Old–new simultaneously | Version observation and recovery mechanism |

### Why Not Test Everything in E2E?

An E2E test can be affected by network, browser, environment, data, and multi-service coordination. If a simple logic bug is only caught via long E2E runs, teams get late feedback, struggle to isolate causes, and tests easily turn flaky.

**Intentional choices:**

- **Unit tests:** Many small logic cases, fast and stable.
- **Contract tests:** Protect interface promises between consumer/provider.
- **Integration tests:** Check transactions, authentication, caching, data, and real dependencies.
- **A few critical E2E tests:** Verify user journeys across the product.
- **Exploratory, performance, accessibility, security testing:** Used according to risks needing exploration/verification.

There is no mandatory ratio like “70% unit, 20% integration, 10% E2E” in Scrum/Agile. Depth must match risk, test reliability, and feedback time.

## 17. Integration Environments and Test Data: Infrastructure for Coordination

Integration cannot happen frequently if shared environments constantly have configs changed, test data deleted by another team, or nobody knows which version is running.

### Common Problems

- UI thinks it is calling the new API version, but the environment still has the old version deployed.
- Testers cannot reproduce two accounts’ permissions because only one shared test account exists.
- Team A’s tests create data and Team B’s tests wipe it mid-run.
- Real secrets/tokens get copied into debug logs in test environments.
- Only one person has permission to deploy environments, creating queues and blocked time.
- CI fails randomly; developers rerun repeatedly, eroding signal value.

### Minimum Policies to Clarify

| Area | Questions to Answer |
| --- | --- |
| **Versions and configs** | Can we tell which service, client, schema, and flags are running? |
| **Self-service rights** | Who can deploy/reset, when is coordination needed, are ephemeral environments available? |
| **Data** | Who creates/deletes it, how are isolation and valid anonymization ensured? |
| **Secrets** | Do test environments use policy-compliant accounts/keys? |
| **Supported versions** | Were old–new clients or external consumers checked? |
| **Error handling** | How are test, environment, data, and product failures triaged? |
| **Recovery** | When an environment breaks, who is responsible and within what timeframe per need? |

### Flaky Tests Are a Feedback-Loop Quality Problem

A test that alternates green and red without clear cause leads to:

1. Developers ignoring serious signals.
2. PRs waiting longer for review/merge.
3. Teams feeling incentivized to skip or indefinitely quarantine tests.
4. Changes failing to integrate frequently.

Teams must measure, classify causes, fix test race conditions, stabilize fixtures/timing, and enforce a **clear quarantine policy with an owner**. “Rerun until green” must never be treated as reliable verification.

## 18. Managing Dependencies Before They Become Blockers

A large status meeting might let everyone know “we are waiting on the API,” without producing decisions or enabling progress.

### Illustrative Dependency Map

| Dependency | Needing Team | Providing Team or Role | Readiness Definition | Risk Signal |
| --- | --- | --- | --- | --- |
| Resume-lesson contract | UI | Learning Progress | Request/response/error codes/permissions locked | Empty state unclear |
| Course permission rules | UI + API | Identity/Product | Expired access, account switch, test examples | Two differing interpretations |
| Integration environment | All teams | Platform/Operations | Proper versions, config, data, and access | Flaky tests, deploy waits |
| Migration | API/client | Data and Operations | Compatibility, reconciliation, recovery plan | Old clients still active |
| Release telemetry | Product/Ops | UI + API | Meaningful events, privacy preserved | Success logged when request merely started |

### While Uncertainty Remains

Teams can:

- Pick a **sufficiently clear slice** to verify independently.
- Write contract examples or tests first instead of coding on implicit assumptions.
- Use mocks/stubs **based on a confirmed contract**, not invented responses.
- Timebox a spike to answer a technical question; output is evidence and a decision, **never calling an un-DoD prototype an Increment**.
- Clarify who holds decision authority and when answers are needed; record impact if delayed.

### Tracking Blocked Meaningfully

An item is marked blocked when a concrete obstacle prevents it from progressing per agreed policy. Record:

- Which item and which boundary are blocked.
- Cause, start time, and who can unblock or decide.
- What parts can safely proceed without creating rework.
- Blocker resolution criteria and review time.

**Blocked time is not automatically subtracted from work item age**; the age of an un-Done item keeps rising. When multiple blockers overlap, intervals must be unioned to know actual blocked time rather than double-counting.

## 19. Coordinating Through Scrum, Kanban, and Feedback Loops

Coordination mechanisms are only useful when they resolve **real decisions or obstacles**, not to increase meeting counts.

### When Multiple Scrum Teams Share One Product

- **Shared Product Goal, Product Backlog, and Product Owner** keep value direction aligned.
- **Shared DoD** gives every team’s Increment the same quality meaning.
- **Refinement and Sprint Planning:** Clarify slices, contracts, risks, and priority order; select work capable of meeting the DoD.
- **Each team’s Daily Scrum:** Developers inspect progress toward their Sprint Goal and adapt their Sprint Backlog; dependency info may need extra direct channels.
- **Sprint Review:** Inspect the Increment and product feedback, not just each team’s % task completion.
- **Sprint Retrospective:** Improve integration, quality, collaboration, and bottlenecks; cross-team issues may need targeted discussions.

### Scrum of Scrums

**Scrum of Scrums** can be a multi-team coordination practice, but it is **not a mandatory event in the Scrum Guide**. If it merely reads status boards to management, it becomes coordination overhead. If it helps teams resolve dependencies, coordinate decisions, and adjust plans, it can be useful.

### Alternative or Complementary Formats

| Mechanism | When Worth Using | Decision Output |
| --- | --- | --- |
| Brief **Contract huddle** | API/schema/permissions have differing interpretations | Examples, owner, version, and required tests |
| **Integration huddle** | Shared pipeline is red or a slice is blocked | Who fixes what, verification method, review time |
| **Kanban flow review** | Many aging, blocked, or reworked items due to dependencies | Adjust WIP, support priorities, flow policies |
| **Community of Practice** | Multiple teams hit similar CI/test issues | Share practices and conditional experiments |
| **Decision record/ADR** | Hard-to-reverse technical decisions affecting multiple teams | Rationale, options, consequences, and review date |
| **Post-incident review** | Cross-team incident | Evidence, safety measures, and blameless improvements |

There is no need to adopt all of them. **Reducing decision wait time** matters more than meeting attendance counts.

## 20. Value Alignment and Technical Alignment Differ

A multi-team product needs alignment on two layers:

1. **Value:** Product Goal, backlog order, user outcome scope, and business impact.
2. **Technical/Quality:** Contracts, CI, DoD, data, permissions, compatibility, operational conditions.

### When Fast-Release Pressure Clashes with Risk

The Product Owner wants to test the “Resume Learning” button early, but the API cannot yet verify permissions after an account switch. Two reactions are both inappropriate:

> “Business is urgent so skip the permission check.”

> “We must build all future video-sync features before letting users try it.”

Teams can **narrow the slice**: open only the most recent lesson for an authenticated account with verified permissions; skip second-by-second video syncing for now. A smaller-scope slice is **still usable and meets quality standards**.

### Responsibilities and Authority

In Scrum, the Product Owner is accountable for value and the Product Backlog; Developers are accountable for building an Increment meeting the DoD and creating/adapting the Sprint plan; the Scrum Master supports Scrum Team effectiveness. Authorities in security, operations, legal, or contracts still participate in decisions within their scope.

**Alignment does not mean every decision requires every person’s signature.** Clear decision boundaries are needed to protect quality without creating useless approval bottlenecks.

## 21. Frequent Integration Does Not Mean Continuous Release

| Concept | Focus | Prerequisites |
| --- | --- | --- |
| **Continuous Integration** | Merge and verify changes frequently | CI, integrated codebase, fast feedback and fixes |
| **Continuous Delivery** | Keep software in a releasable state per policy | Automation, DoD, packaging, quality, and release controls |
| **Continuous Deployment** | Automatically deploy eligible changes to target environments per policy | Technical/operational controls and valid automated decisions |
| **Release** | Open capability to a user group | Product decision, monitoring, permissions, and release criteria |

Teams can run CI many times a day while only releasing after partner obligations or maintenance windows are met. That does not negate the benefits of frequent integration.

### Feature Flags

Flags help separate deployment from feature activation, but require:

- Flag owner, target scope, toggle conditions, and cleanup plan.
- Testing supported flag combinations, especially permission/data boundaries.
- Error monitoring as rollout expands.
- Not treating flags as a pass for known security bugs or work failing the DoD.

### Rollback Does Not Undo All Data

Code rollback can recover a UI bug, but it **does not automatically restore badly migrated or overwritten data**. When schemas and multiple services deploy at different times, true recoverability must be evaluated—not just having an old-version deploy button.

## 22. Observability and Post-Integration Feedback

Production environments have traffic, data, client versions, and behaviors that test environments do not fully simulate. **Responsible observation** is needed to catch remaining mismatches.

| Signal | Helps Detect | Interpretation Limits |
| --- | --- | --- |
| **API error rate** | Failing requests or unavailable services | HTTP 200 can still be wrong in business logic |
| **Latency percentiles** | Users experiencing tail latency | Requires appropriate load, environment, and sample |
| **Contract/compatibility failures** | Incompatible provider or client versions | Tests must reflect supported versions |
| **Permission/data errors** | Severe security and integrity risks | Avoid logging excessive sensitive data |
| **Task success/funnel** | Whether users actually open the right lesson | Events can be missing/wrong; must preserve privacy |
| **Incidents/recovery** | Incident response capability | Incident counts depend on detection capability |
| **Blocked time/rework** | Waiting or rework from team boundaries | Needs consistent item definitions and sets |

**Post-release monitoring does not replace pre-release testing**, especially for permission and data-loss risks. Teams need to know who can stop a rollout, who fixes issues, how to reach other teams, and how to reconcile data.

## 23. Measuring Integration Effectiveness: Looking at the Whole Product Flow

### Metrics to View Together

| Group | Example Metrics/Signals | Questions to Answer |
| --- | --- | --- |
| **Change size** | Branch age, PR size, integration interval | Are large, hard-to-verify batches accumulating? |
| **CI health** | Pipeline duration, classified failures, flakiness, fix time | Is feedback fast and trustworthy? |
| **Workflow** | WIP, throughput, work item age, cycle time, blocked duration | Are cross-team slices moving steadily to Done? |
| **Integration quality** | Contract errors, API/schema rework, late-found defects | Are mismatches caught earlier? |
| **Operational quality** | Incidents, data impact, recovery time | Is speed traded for risk? |
| **Product value** | Task success, qualitative feedback, outcomes | Has the Increment served real needs? |
| **Sustainability** | Overtime, specialist dependency, interruption rate | Are improvements sustained without burnout? |

### Cross-Team Dependency Wait Calculation

Suppose four **Done** items have consistent measurement data:

| Item | Cycle time | Dependency wait time |
| --- | ---: | ---: |
| A | 6 days | 2 days |
| B | 8 days | 3 days |
| C | 4 days | 1 day |
| D | 10 days | 4 days |
| **Total** | **28 item-days** | **10 item-days** |

With non-overlapping wait intervals:

\[
\text{Wait time ratio in set} = \frac{10}{28}\times100\% \approx 35.7\%
\]

The median cycle time of 4, 6, 8, 10 days is:

\[
\frac{6+8}{2}=7\ \text{days}
\]

**Do not interpret “35.7% wait time” as “35.7% of staff productivity lost”**. This is total item duration, not labor hours; waiting on a dependency does not mean all team members sit idle.

Four items are too few for stable forecasting. Un-Done items, work types, measurement definitions, and longer observation windows must also be examined.

### Avoiding Misguided Optimization

- High merge counts do not automatically mean high value.
- Throughput rising from splitting tiny tickets does not automatically mean users are better served.
- Faster pipelines obtained by dropping critical tests can increase production incidents.
- Cycle time dropping because aging items are excluded from the sample creates an illusion of improvement.
- Do not rank developers/teams by PR counts or bugs fixed.

## 24. End-to-End Case Study: Three Teams Building “Resume Learning”

### 24.1. Goal and Slice

**Product Goal:**

> “Learners can reliably resume learning on their regular devices without losing confirmed progress or seeing another account’s data.”

Three teams collaborate on one slice:

> “An authenticated learner opens the right most-recent entitled lesson from the homepage; cases with no lesson or dependency errors display properly.”

A **Sprint Goal** might be:

> “Provide an integrated, secure path from the homepage to the latest valid lesson, with clear feedback when resuming is not possible.”

The Sprint Goal guides work selection and adaptation within the Sprint, rather than being three independent team task lists.

### 24.2. Contract Agreed Early

Before heavy coding, teams lock in:

- Identity comes from the authoritative server-side authentication context.
- “Most recent” rule and tie-breaking follow confirmed business logic.
- Course permissions can be revoked and must be checked accordingly.
- API distinguishes **no valid lesson** from **unable to read data**.
- Client has clear loading, error, and empty states.
- Tests cover switching accounts on the same device and stale late responses.
- Shared DoD and integration evidence are understood identically across teams.

### 24.3. Integration Path Instead of Waiting Until Sprint End

| Illustrative Milestone | Small Change | Verification |
| --- | --- | --- |
| Step 1 | Lock AC, contract, and permissions | Teams use shared business examples |
| Step 2 | API returns empty state and test data per contract | Provider–consumer contract test, UI smoke |
| Step 3 | API integrates permissions and DB | Integration tests for right account/entitled course |
| Step 4 | UI opens valid lesson, handles errors | One key E2E, accessibility checks |
| Step 5 | Check concurrency/cache/telemetry | Stale response tests, CI, review, and DoD |
| When eligible | Release per policy | Data guardrails, monitoring, and feedback |

This is an **illustrative learning sequence**, not a rigid timeline commitment or mandatory architecture.

### 24.4. A Defect Caught Before Done

Integration testing discovers:

> A logs out, B logs in on the same device, and A’s late progress-read response arrives and could update B’s UI.

**Teams coordinate to fix it:**

1. Write a reproduction test with synthetic data while protecting sensitive info.
2. Analyze session/cache boundaries and where the API must enforce permissions.
3. Adjust design per policy; do not merely hide content in the UI to mask wrong data.
4. Rerun relevant security/integration/E2E tests, keeping the pipeline trustworthy.
5. Document the decision and regression test to prevent recurrence.

Defects caught **early** are learning opportunities that protect users. **Ignoring defects or calling it Done while tests fail** is what destroys quality.

### 24.5. One Team’s Code Is Done, the Increment Is Not

The UI team may note their technical tasks are handed off; yet if the API still returns unauthorized data, **the product slice has not met the DoD**.

Clarify:

- Which technical parts are integrated and verified?
- Which risks prevent the slice from being usable?
- Is another independent slice DoD-compliant and ready to deliver?
- How must the Product Owner and Developers adjust Sprint Goal scope/forecast?

Do not confuse **completing a component** with **completing an Increment**.

### 24.6. After the Sprint

In the Sprint Review, the teams demonstrate the Increment and real feedback, not just each team’s ticket status. In the Retrospective, teams examine **why the contract/cache issue was not tested earlier**, whether reviewer or environment bottlenecks exist, and what needs to change next Sprint.

This is **empiricism and continuous improvement**, not simply adding more reporting meetings.

## 25. Second Case Study: Mobile and API Releasing on Different Cadences

Mobile apps may stay on users’ devices for weeks before updating, while the backend deploys frequently. Schemas must also migrate carefully to avoid corrupting data.

### Risks

- API changes a field, breaking parsing on older mobile apps.
- New schema breaks reads/writes from older APIs.
- Feature flag turns on in the client before the backend supports the contract.
- API team does not know external partners still rely on old versions.
- Backend rollback does not restore corrupted migration data.

### Coordination Approaches to Try

1. Identify consumers and versions **within the support scope**.
2. Evolve contracts compatibly when feasible, testing old–new paths.
3. Use incremental data migration and reconciliation strategies.
4. Move backend and client through independently verifiable milestones.
5. Enable new capabilities only when DoD and release criteria are met.
6. Monitor errors, versions, and user impact; keep clear authority to halt/expand rollout.
7. Clean up old compatibility paths/feature flags once confirmed unnecessary.

There is no single mandatory release cadence for every team; **compatibility, quality, and decision rights** must hold across differing rhythms.

## 26. Four-Week Integration Improvement Experiment Plan

### Week 1 — Clarify the Problem and Baseline

- Pick one user flow spanning multiple teams.
- Map start/finish points and where items commonly get blocked.
- Gather baseline data on integration failures, contract rework, work item age, and pipeline flakiness.
- Compare current DoD, decision rights, data, and contracts.

**Output:** Dependency map and a measurable hypothesis.

### Week 2 — Try One Small Change

- Lock business/contract examples before heavy coding.
- Write contract tests at frequently failing boundaries.
- Split changes into early-verifiable slices.
- Integrate frequently at a feasible cadence while keeping reviews and DoD.

**Output:** A few small slices with evidence crossing team boundaries.

### Week 3 — Observe and Handle Obstacles

- Classify pipeline failures before fixing or quarantining tests.
- When items age or block, prioritize unblocking dependencies before pulling large batches of new work.
- Check test environment and test data readiness.
- Log side effects plus developer, tester, and operations feedback.

**Output:** Observational data, evidence-based adjustments, and guardrails.

### Week 4 — Evaluate and Decide

- Compare similar item types and cycle-time/blocked distributions, not just averages.
- Check whether contract errors were caught earlier, and how flaky tests and production incidents changed.
- Note confounding factors in the same period: partner APIs, reviewer capacity, holidays, story splitting.
- Decide to keep, adapt, drop, or observe longer; update integration practices and shared knowledge.

**Output:** Bounded conclusions, not an achievement leaderboard.

### Experiment Template

~~~text
PROBLEM:
  Cross-team stories are only tested with the real provider after many days.

HYPOTHESIS:
  Clarifying contracts early and verifying each change can reduce
  API wait time and integration rework cycles.

INTERVENTION:
  Lock request/response/error examples before heavy coding.
  Provider/consumer jointly maintain contract tests.
  Integrate small slices at a feasible cadence.

MEASURE:
  Work item age, API-caused blocked duration,
  contract errors caught pre/post-merge,
  cycle time and pipeline health.

GUARDRAILS:
  DoD, authorization, supported-version compatibility,
  data integrity, recoverability, overtime.

DECISION:
  Keep / adjust / drop / gather more data.
  Record confounders, decision-maker, and review date.
~~~

## 27. Common Mistakes

| Mistake | Why Harmful | How to Improve |
| --- | --- | --- |
| **Each team’s code Done equals PBI Done** | No usable Increment yet | Use a shared DoD and verify cross-team behavior |
| **An end-of-cycle Integration Sprint** | Bugs pile up late, hard to fix | Integrate slice-by-slice during development |
| **Green pipeline equals full quality proof** | Misses permissions, data, users | Test by risk and DoD |
| **Contracts as never-updated documents** | Provider/consumer silently drift | Verify with tests and manage versions |
| **Mocks replacing all real integration** | False-green tests | Verify providers and run integration tests |
| **Breaking old clients because backend deployed** | Users/partners hit errors | Compatibility and transition plans |
| **Assuming code rollback undoes migrations** | Data may be unrecoverable | Reconciliation, backups, restore plans |
| **Every change waiting on one specialist approval** | Queues grow | Decision rights and backup reviewers |
| **Scrum of Scrums merely reading status** | Lots of meetings, blockers remain | Pick dependencies and decisions needing action |
| **Rerunning CI until green** | Hides flaky tests/real bugs | Classify and improve tests/environments |
| **Merges/person as integration KPI** | Optimizes activity over value | Measure flow, Increments, quality, and outcomes |
| **Skipping permissions to hit a deadline** | Severe data risks | Keep mandatory standards, safely narrow scope |
| **Feature flags turning buggy code into Done** | Faulty paths can be enabled | Verify supported states, DoD |
| **Each Scrum Team on one product having its own DoD** | No shared Increment standard | Jointly define and follow one DoD |
| **Using E2E for every case** | Slow/flaky pipeline | Balance unit, contract, integration, and E2E |
| **Double-counting overlapping blocked times** | Exaggerates actual wait time | Union blocked intervals per item |
| **Blaming integration bugs on the “dependency team”** | Hides systemic causes | Use timelines and decision rights to learn |
| **Copying one pipeline across all repo types** | Over-testing or missing risks | Shared quality, context-appropriate execution |
| **Releasing before incident owners are clear** | Slow recovery | Clear owners, telemetry, halt authority, runbooks |

## 28. Practice Exercises

### Exercise 1 — Where Is “Done”?

The UI team merged, API returns 200, and Identity fixed permissions. Yet no integration test exists and cross-account access tests are failing.

**Task:** Distinguish local technical Done from an Increment meeting DoD; list required actions before calling the slice complete.

### Exercise 2 — Creating a Shared DoD

Two Scrum Teams work on an online learning platform: one builds UI, the other builds API/data.

**Task:** Propose a shared DoD with at least six verifiable criteria groups and two applicability conditions when changes carry relevant risks.

### Exercise 3 — Decision Rights and Dependencies

A story still has “most recent lesson” undefined, the API lacks finalized error codes, and a migration awaits approval.

**Task:** Build a table of questions, authorized decision-makers, participating teams, safe ways to proceed, and required evidence.

### Exercise 4 — Small API Contract

Design an endpoint returning the latest entitled lesson for an authenticated account.

**Task:** Describe the request, success, no-lesson, unauthenticated, and dependency-failure cases; identify business assumptions needing confirmation.

### Exercise 5 — Not Breaking Old Consumers

API v1 uses `"lessonId"`, while v2 wants `"lesson_id"` before older mobile apps update.

**Task:** Design a compatibility roadmap, contract tests for both versions, and criteria for retiring the old field.

### Exercise 6 — Sensitive Data Migration

Learning progress adds a version number; old clients do not send this field yet.

**Task:** Outline expand–migrate–contract, required tests, safety criteria, reconciliation approach, and why code rollback may not restore data.

### Exercise 7 — Risk-Based CI Pipeline

Unit tests pass, yet Auth–API–DB frequently breaks; CI runs slowly and has one flaky test.

**Task:** Design test layers, flaky-test handling, integration/release decision gates, and team responsibilities.

### Exercise 8 — Late Stale Response

A logs out, B logs in on the same device; A’s stale progress response arrives late.

**Task:** Write three test cases: logic, Auth/API/cache integration, and E2E. Specify what must never happen.

### Exercise 9 — Calculating Wait Time

Four Done items have cycle times of **6, 8, 4, and 10 days**; non-overlapping cross-team wait times are **2, 3, 1, and 4 days** respectively.

**Task:** Calculate wait ratio by total duration and median cycle time; explain interpretation limits.

**Suggested Answer:** **10/28 ≈ 35.7%**, median **7 days**. Do not infer staff idle-time percentage.

### Exercise 10 — Which Cross-Team Meetings Are Worth Keeping?

Five teams hold a 60-minute daily Scrum of Scrums mostly reading tickets without resolving dependencies.

**Task:** Propose better content, attendees, and cadence; state when to use contract huddles or asynchronous channels.

### Exercise 11 — Feature Flags and DoD

Code sits behind a default-off flag, yet authorization tests on the enabled branch fail. Someone suggests calling it Done because “nobody turned it on.”

**Task:** Evaluate against DoD, risk, and release criteria without using flags to bypass quality.

### Exercise 12 — Four-Week Experiment

Teams frequently block on mid-Sprint API contract changes. They want to lock examples before coding, run contract tests early, and keep PRs small.

**Task:** Define hypothesis, baseline, intervention, metrics, guardrails, decision-maker, and review timeframe; point out confounders.

### Exercise 13 — Versioning Across Release Cadences

Backend deployed v2; 30% of mobile apps still use v1. The team wants to delete the old field.

**Task:** List information needing verification and propose a roadmap that avoids breaking supported clients.

### Exercise 14 — Post-Incident Review

Some learners cannot open lessons after a release because older clients treat `"204 No Content"` as an error; the pipeline only tested the new client.

**Task:** Describe systemic causes without blaming individuals; propose updates to tests, version matrices, telemetry, and accountability.

### Exercise 15 — Good Integration Yet Unused

Contract tests are green, the Increment meets DoD, and the release succeeded; yet the “Resume Learning” button sees low usage.

**Task:** Distinguish integration quality from product outcomes; propose a qualitative study and funnel with clear denominators while preserving privacy.

## 29. Checklist for Frequent Integration with Shared Quality Criteria

- [ ] Are product goals and **behavioral slices** clear rather than just team-specific technical tasks?
- [ ] If multiple Scrum Teams share one product, do they share **Product Goal, Product Backlog, Product Owner, and DoD**?
- [ ] Are AC, DoD, integration policy, and release criteria clearly distinguished?
- [ ] Do teams understand **start/finish points, decision rights, and dependencies**?
- [ ] Do API contracts cover requests/responses, errors, semantics, permissions, and versions?
- [ ] Are contracts verified across provider/consumer rather than isolated mocks alone?
- [ ] Are changes split into small parts that integrate frequently?
- [ ] Does the CI pipeline have reliable fast checks and risk-based test layers?
- [ ] Are pipeline failures triaged rather than rerun until green and ignored?
- [ ] Are cross-team data and permission tests run when relevant changes occur?
- [ ] Do test environments have clear versions, configs, and data without unauthorized real secrets?
- [ ] Are old and new consumers tested per support policy?
- [ ] Do schema migrations include compatibility, reconciliation, and recovery checks?
- [ ] Do blocked items record causes, coordinators, and review dates?
- [ ] Do cross-team meetings produce decisions and unblock real obstacles?
- [ ] When cross-team tests fail, do teams collaborate to fix rather than pass blame?
- [ ] Are feature flags kept from replacing authorization or DoD?
- [ ] Is an Increment only called Done when **integrated, usable, and meeting DoD**?
- [ ] Are merge, deploy, release, and outcome clearly distinguished?
- [ ] Are telemetry, incident response plans, and halt/expand rollout authority in place?
- [ ] Do flow/CI/rework/quality metrics have clear baselines, periods, and denominators?
- [ ] Are un-Done items and user risks tracked rather than just merged PR counts?
- [ ] Do improvement experiments have hypotheses, guardrails, and post-trial decisions?
- [ ] Are results shared for team learning rather than individual ranking?

This checklist exists to **protect the Increment and quality**, not to force every change through every test type or invite everyone to every meeting.

## 30. Summary

- **Frequent integration** puts small changes through shared verification, catching contract, data, permission, and behavioral mismatches while fixes are still cheap. Code merges or green builds alone are not enough.
- **One Increment needs one shared meaning of Done.** When multiple Scrum Teams share one product, they share the Product Goal, Product Backlog, Product Owner, and must mutually define and follow one Definition of Done.
- **AC, DoD, integration policy, and release criteria** play different roles but must complement one another to prevent “local Done.”
- **API contracts, versions, and schemas** need compatibility strategies and incremental testing; data migrations cannot be treated like ordinary code changes.
- **Cross-team testing must guard risky boundaries:** identity, permissions, caching, retries, concurrency, old–new clients, and user behavior.
- **CI, contract/integration tests, TDD, reviews, and early feedback** reduce rework; reliable pipelines and environments are prerequisites for fast coordination.
- **Coordination should focus on dependencies and decision rights**, not multiplying status-reading meetings. Scrum, Kanban, and XP offer complementary practices by context.
- **Measure workflow, quality, and value together:** work item age, blocked time, cycle time, integration defects, incidents, and user experience. Never use merge counts to measure individual productivity.
- **Safe releasing** requires DoD, version controls, privacy, telemetry, and response capability; feature flags do not excuse skipping mandatory standards.

When multiple teams say **“my part is Done,”** ask: **“Do those parts already work together, meet a shared quality standard, and produce an Increment that users can actually use?”**
