# Maintaining Essential Documentation Alongside Decision Traceability

## Learning Objectives

After this lesson, you can:

- Explain why **Agile values working software over comprehensive documentation** without implying zero documentation, skipped change control, or missing accountability.
- Distinguish **useful living documentation** from ceremonial, stale, duplicate documentation or paperwork created solely for one approval step.
- Determine **just-enough documentation scaled to risk**, audience, lifecycle, and real product constraints.
- Build a **bidirectional traceability** chain across goals/needs, decisions, backlog items, acceptance criteria, implementation, tests, releases, and feedback.
- Write a concise **Architecture Decision Record (ADR)** or business decision record covering context, options, rationale, impacts, authority, and review triggers.
- Leverage **Git, code review, docs-as-code, tests, CI, API contracts, and release records** to cut manual updates and keep documentation consistent.
- Distinguish **decision logs** from **audit logs**, and **technical traceability** from **compliance evidence**; protect private information and manage retention periods.
- Apply these practices to an online learning platform example: **enrollment, lesson access rights, learning progress, and releasing changes**.
- Spot anti-patterns in documentation and traceability, then propose a small, measurable improvement experiment.

## 1. Introduction: The System Works, Yet Nobody Knows Why It Behaves That Way

An Agile team builds an online learning platform. Version one lets learners **enroll in free courses and open private lessons**. Several Sprints later, a new requirement arrives:

> "For paid courses, learners may open private lessons only with valid enrollment and confirmed payment entitlement."

Developers inspect the code and find three separate permission checks. The Product Owner recalls a past trial-account exception. A tester uncovers an old cancellation scenario but nobody knows **who approved that rule**. Operations worries legacy clients depend on an API field slated for deletion.

The root issue is rarely lacking hundreds of specification pages. The team lacks a few essential facts:

1. **Current active business rules** and approved exceptions.
2. **Design decision rationale** and options previously weighed.
3. **Affected implementation items, tests, and releases.**
4. **Authorized decision-makers** confirming changes to access, data, and contracts.
5. **Review triggers** when original assumptions stop holding.

When teams cannot trace these facts, a seemingly tiny change causes access bugs, repeated rework, and debates settled by personal memory.

**Takeaway:** Essential documentation is not a thick binder for its own sake. It is **discoverable, trustworthy, well-linked knowledge enabling teams to decide and change software safely**.

### 1.1. Two Opposing Risks

| Extreme | Symptoms | Consequences |
| --- | --- | --- |
| **Failing to capture vital knowledge** | Rules live in one person's head; decisions settle in chat and vanish; tests and backlog stay unlinked. | Re-debating past choices, risky edits, lost accountability. |
| **Excessive documentation detached from product** | Docs duplicate code, multi-round approvals, hundreds of unread pages, descriptions diverging from live systems. | Long queues, illusion of control, stale info driving bad decisions. |
| **Just-enough, maintained documentation** | Records only what code cannot easily convey, links to evidence, has owners and review triggers. | Understandable decisions, verifiable changes, lower upkeep cost. |

There is no "standard Agile page count." Just enough is determined by **risk, audience, product lifecycle, and applicable obligations**.

## 2. Understanding the Agile Value on Documentation Properly

The Agile Manifesto values **"Working software over comprehensive documentation."** It also explicitly notes there is value in the items on the right, though the items on the left are valued more.

This **does not mean**:

- Source code is the only documentation needed.
- Decisions or rationale never need recording.
- Approval workflows never apply when risk or duties demand them.
- Production behavior needs no explanation.
- Mandatory security, data, operational, or compliance docs can be skipped.

It reminds us **never to mistake producing paperwork for proving the product is useful and meets quality standards**.

### 2.1. Documentation Value Is Measured by How Well It Enables Action

Good documentation helps:

- A new Developer learn **access rules** and why a check must stay.
- A Product Owner explain **which option was chosen** and when to revisit it.
- A tester identify **critical scenarios** to guard.
- An operator locate a **recovery runbook** during a release issue.
- An internal reviewer verify **decisions, required sign-offs, and test evidence**.
- Customers understand **committed behavior and boundaries**.

If a document has no readers and guides no decisions, ask whether to **trim, automate, consolidate links, or retire it**.

### 2.2. Documentation Does Not Prove Quality on Its Own

A spec stating "unenrolled users cannot view private lessons" **does not prove** the API actually blocks access. Verification requires tests and operational checks.

Conversely, a green test does not explain **why** the team chose a specific revocation edge-case policy. Decision records and tests **complement each other**.

### 2.3. Never Call Documentation Waste Merely Because It Is Non-Executable

Some knowledge cannot—and should not—be reverse-engineered from code:

- Who holds authority to **accept which risks**?
- Why pick this progress-sync rule over an alternative?
- Which assumptions drove picking a given vendor?
- Which fields **must never be logged**?
- Restoring DB to which point risks losing valid updates?
- Which laws, contracts, or audit requirements apply **to this organization**?

When those answers matter, **concise, accurate, searchable records** sharply reduce the cost of future change.

## 3. Classifying Documentation by User and Risk

Not every conversation deserves an ADR, nor every PBI a long specification. Classify by **decisions and evidence that need preservation**.

| Document Group | Primary Readers | Typical Minimum Content | When to Update |
| --- | --- | --- | --- |
| **Product goals & context** | Product Owner, Developers, stakeholders. | Product Goal, needs, hypotheses, target outcomes. | When goals, hypotheses, or evidence shift. |
| **Product Backlog / PBIs** | Product Owner, Developers. | Desired behavior, priority rationale, acceptance conditions. | During refinement, slicing, or requirement shifts. |
| **Domain business rules** | PO, Developers, testers, support. | Terms, constraints, examples, key exceptions. | When access, enrollment, or progress policies change. |
| **ADRs / decision logs** | Developers, ops, design owners. | Context, options, rationale, trade-offs, links, status. | When a significant decision is made or superseded. |
| **API / event contracts** | Providers, consumers, testers, ops. | Request/response, semantics, errors, compatibility, versions. | When public interfaces or data meanings change. |
| **DoD & quality policies** | Scrum Team, quality reviewers. | Shared bar for Increment completion. | When shared standards or product risks shift. |
| **Tests & CI evidence** | Developers, QA, reviewers. | Verified rules, environments, execution results. | Alongside code and risk changes. |
| **Runbooks, release & restore plans** | Deployers, operators, support. | Trigger rules, alerts, rollback/recovery, contacts. | When systems, tools, or operational risks change. |
| **Data / security policies** | Security, engineering, legal where applicable. | Access rules, retention, data handling, risks, controls. | When data, legal/contract duties, or architecture shifts. |
| **Feedback & improvement notes** | PO, Scrum Team, stakeholders. | Evidence, priority changes, or next experiments. | After incidents, releases, Reviews, or research cycles. |

**Note:** These names are **common organizational patterns**, not mandatory Scrum artifacts or universal legal checklists. Organizations must confirm exact duties from actual contracts and regulations.

## 4. How Much Is "Just Enough"? Use a Risk Lens

### 4.1. Two Decisions Do Not Need Equal Paperwork

**Decision A:** Rename an internal method unused by external consumers.

**Decision B:** Migrate existing learner progress from `completed: boolean` to `progressStatus` while legacy mobile clients still run.

A likely needs only a **clear commit message, review, and relevant tests**. B typically requires clarifying **data semantics, compatibility plan, migration steps, rollback/roll-forward options, reconciliation criteria, and decision accountability**.

Both are "code changes," yet **impact and reversibility differ sharply**.

### 4.2. Illustrative Matrix for Documentation Depth

| Impact If Wrong | Reversibility | Likely Documentation / Evidence Needed |
| --- | --- | --- |
| **Low** | **Easy** | Clear change note in PBI/commit, tests, and peer review. |
| **Medium** | **Relatively easy** | Acceptance examples, code/test links, short decision note if notable trade-offs exist. |
| **High** | **Hard** | ADR or decision record, options analysis, contracts, tests, migration/recovery plan. |
| **Very high / regulated control** | **Hard** | Evidence per real policy/duty: approval rights, verification, audit trail, access control, retention. |

This table is a **thinking aid**, not a mandate that every company institute four approval tiers.

### 4.3. Questions to Size Documentation Depth

1. Who must understand this decision **when its author is absent**?
2. If wrong, what happens to **user rights, money, data, privacy, safety, or contracts**?
3. Does the choice span **beyond one team or one release**?
4. Is it hard to **reverse** or recover affected data?
5. Are there **statutory, contractual, or policy obligations** to prove?
6. What is already reliably captured in **code, tests, or tooling**, and what is missing?
7. Who owns keeping this knowledge **accurate and findable**?
8. Does upkeep cost stay proportionate to **risk reduced**?

Lacking facts to classify? Record **assumptions and who must confirm**, never fabricate a compliance rule.

## 5. How Decision Traceability Differs from Task Status Tracking

**Traceability** is the ability to follow meaningful links across **needs, choices, implementation, verification, and outcomes**.

Someone may query in either direction:

- **Requirement to evidence:** "Why check course access before opening a lesson? Where is it implemented, tested, and in which release?"
- **Change back to rationale:** "Which decision or requirement drove this permission commit? Who must review further edits?"

A board with only `Todo → Doing → Done` **cannot answer** either question.

### 5.1. Reference Traceability Chain

```mermaid
flowchart TD
    G["Product goal / user need"] --> R["Rules, hypotheses, and risks"]
    R --> D["Decision record / ADR"]
    R --> P["PBI and acceptance criteria"]
    D --> P
    P --> C["PR / commit / code / API contract"]
    C --> T["Automated tests + verification evidence"]
    T --> I["Increment meeting DoD"]
    I --> L["Release / version / rollout"]
    L --> O["Telemetry + support + feedback"]
    O --> B["New decisions / backlog adaptation"]
    B --> G
```

This diagram shows **potentially useful links**, not a rule forcing every PBI to have its own ADR, every commit its own sign-off, or every tiny fix through nine rigid gates.

### 5.2. Questions Bidirectional Traceability Should Answer

| Starting Point | Question | Useful Links |
| --- | --- | --- |
| **Product Goal** | Which slices advance this goal? | Backlog items, outcomes, related releases. |
| **Business rule** | Who clarified it, and where is it tested? | Decision log, examples, PBI, acceptance tests. |
| **ADR** | Where was this decision applied? | Code, schema, API contracts, migration plans. |
| **Pull request / commit** | Why this edit? Which risks must stay guarded? | PBI, decision record, tests, reviews. |
| **Failed test** | Which business or quality condition broke? | Acceptance criteria, requirement, or risk. |
| **Release version** | Which changes and decisions shipped here? | Artifact, changelog, test evidence, flags. |
| **Production incident** | Which decisions or assumptions need revisiting? | Incident record, runbook, ADR, improvement backlog. |

### 5.3. Traceability Need Not Be a Giant Spreadsheet

Small systems can rely on **URLs and stable IDs** connecting PBIs, pull requests, ADRs, and CI. Readers only need to find **trustworthy origins and proof**, without copying long prose across tools.

Build a consolidated table only when:

- Stakeholders need cross-cutting scope and status visibility.
- Generation and upkeep can be largely automated.
- Link evidence serves real audits, risk governance, or decisions.

Never maintain **three separate manual copies of the same acceptance criteria** that drift out of sync.

## 6. Example Traceability Chain for Lesson Access Rights

Suppose the team confirmed:

> **Learners may open private lessons in paid courses only with valid access rights backed by enrollment and confirmed payment from a trusted source.**

A concise traceability chain can look like this:

### 6.1. Illustrative IDs

| Type | Example ID | Content |
| --- | --- | --- |
| **Product Goal / outcome** | GOAL-01 | Learners enroll and start studying safely. |
| **Rule** | RULE-04 | Private paid-course lesson access backed by trusted entitlement data. |
| **Decision** | ADR-007 | Enforce access policy server-side; never trust client-supplied flags. |
| **PBI** | PBI-026 | Enforce private lesson access rules for paid courses. |
| **Acceptance criteria** | AC-026-1/2/3 | Valid access, unconfirmed payment, wrong account. |
| **Verification** | TEST-ACCESS-11 | Access integration tests covering identity spoofing and state. |
| **Code change** | PR-184 | Consolidate access checks into unified server policy. |
| **Release** | REL-2.6 | Release carrying access changes. |
| **Feedback** | OBS-015 | Zero unauthorized opens observed in window; one edge case to clarify. |

**All IDs and data in this table are fictional examples**, pointing to no real project. Real products must establish and verify actual links.

### 6.2. From Rule to Behavioral Tests

```gherkin
Feature: Private lesson access for paid courses

  Scenario: Valid enrollment and trusted payment confirmation
    Given Lan is signed in to Lan's account
    And Lan holds a valid enrollment for "Advanced Java"
    And Lan's payment entitlement is confirmed by a trusted source
    When Lan requests a private lesson in the course
    Then Lan is permitted to view the lesson per current policy

  Scenario: Payment not yet confirmed
    Given Nam is signed in with a valid enrollment for "Advanced Java"
    And payment entitlement is not confirmed per policy
    When Nam requests a private lesson
    Then the system denies access to private content

  Scenario: Cannot borrow another user's access
    Given Lan holds valid entitlement for "Advanced Java"
    And Nam is signed in to Nam's account
    When Nam attempts to open a private lesson via Lan's old link
    Then the system does not grant Nam access based on Lan's entitlement
```

Confirm scenarios with authorized business owners. Gherkin **does not run automatically** without step bindings, test data, and environments. Refunds, trial access, and enrollment cancellation rules also need verification when applicable.

### 6.3. From Pull Request Back to Decision

A concise PR description:

```text
PR-184 — Server-side access check for paid lessons

Rationale: RULE-04, PBI-026, ADR-007
Change: verify entitlement before serving private lesson content
Evidence: TEST-ACCESS-11 + CI integration run results
Risk: never trust client-supplied payment flags
Compatibility: no public API changes in this PR
Target release: REL-2.6 (confirm only after actual release)
```

Post-release, the release record **links to merged PRs and real built artifacts**, without rewriting commit history to pretend everything went to plan.

### 6.4. Traceability Alone Does Not Prove Rules Are Right

Even with complete links, verify:

- Does the PR genuinely implement the agreed check?
- Do tests run with **valid data and realistic conditions**?
- Does the deployed artifact actually contain that commit?
- Could production access checks be bypassed via another endpoint?
- Did new feedback or incidents invalidate the decision?

**Traceability points to evidence; it never substitutes for evidence quality.**

## 7. Recording Decisions with ADRs: Capture Rationale, Not Just Conclusions

An **Architecture Decision Record (ADR)** is a short document capturing a **notable design or architectural decision**, its context, and consequences. Despite "architecture" in the name, teams can use similar **decision logs** for major data, API, or operational choices.

ADRs are not a mandatory Agile or Scrum format.

### 7.1. When to Write an ADR

Helpful when a decision:

- Spans multiple teams or modules.
- Involves **viable alternatives** and memorable trade-offs.
- Is expensive to reverse (data models, public APIs, core tech choices).
- Touches authorization, privacy, integrity, or reliability.
- Needs clear rationale **if reconsidered later**.
- Risks repeated re-litigation once context fades from memory.

Skip ADRs for variable renames, minor bug fixes, or CSS tweaks.

### 7.2. Lightweight ADR Template

```text
ADR-[id] — [Decision Title]

Status: Proposed | Accepted | Superseded | Rejected
Date: [decision date]
Participants / authority: [roles, delegated owners]
Context:
- Problem to solve
- Known constraints and evidence
- Open uncertainties

Options considered:
A. [Pros/cons and risks]
B. [Pros/cons and risks]

Decision:
- Chosen option and scope

Rationale:
- Why this option beat alternatives

Consequences / trade-offs:
- Gains, costs, remaining residual risks

Links:
- Relevant Product Goal / PBI / API / tests / PR / runbook

Review conditions:
- Evidence or context shifts requiring reassessment
```

Status labels here are **example conventions**. Define clearly who approves an ADR and how superseding works.

### 7.3. Concrete ADR Example

```text
ADR-007 — Server-side authorization check for private lessons

Status: Accepted (teaching example)
Context:
- Platform supports free courses and is adding paid courses.
- Client can hide/show lesson buttons but cannot serve as a trusted
  source for identity or payment status.
- Must prevent other accounts from reusing an enrolled user's link.

Option A:
- UI checks entitlement and toggles button visibility only.
Pro: fast UI change.
Risk: users can call APIs directly, bypassing UI checks.

Option B:
- Server verifies identity, enrollment, and entitlement before
  returning private content; UI reflects state.
Pro: enforces control at the trust boundary.
Cost: needs entitlement data contract and integration tests.

Decision:
- Select B across all endpoints serving private lesson content.
- Never trust client-supplied "paid=true" flags.

Links:
- GOAL-01, RULE-04, PBI-026, TEST-ACCESS-11, PR-184

Review conditions:
- New access models or shifts in entitlement source of truth,
  triggering rule and test updates.
```

This is an **illustrative ADR**. Real projects must specify the exact trusted entitlement mechanism; an example never substitutes for real security design.

### 7.4. Never Rewrite History to Hide a Changed Decision

Suppose ADR-007 is later replaced by ADR-012 when trial access and organization licenses arrive. Never edit ADR-007 silently as if the team always knew the new rules.

Preserve history cleanly:

1. Mark **ADR-007: Superseded by ADR-012**.
2. ADR-012 states **new context, rationale, and risks**.
3. Link updated PRs, APIs, tests, and releases.
4. Ensure "current" docs point to the new ADR so readers never follow expired rules.

Transparent history shows **design evolved with evidence**, preventing confusion between changing needs and forgotten context.

## 8. Decision Logs, Audit Logs, and Git History Are Not the Same Thing

All three complement each other yet answer different questions.

| Type | Core Question | Example | Limitation |
| --- | --- | --- | --- |
| **Decision log / ADR** | **Why** was this chosen? Who decided and accepted trade-offs? | Decision to enforce entitlement server-side. | Does not record actual runtime events. |
| **Git / PR history** | **What code or doc changed**, who reviewed, and which version holds it? | PR adding `LessonAccessPolicy` and tests. | Commits rarely explain full business policy rationale. |
| **Audit log / event history** | **What actions/events actually occurred** on the system under authorized tracking? | Policy log recording role changes by authenticated actor. | Valuable only when trustworthy, intact, protected, and properly retained. |
| **CI / test evidence** | **Which checks ran** on which version/env, and with what result? | Access tests executed against defined commit and env. | Passing never proves un-tested risks are absent. |
| **Release record** | **Which version, when, where**, and under what terms? | Artifact v2.6 deployed and flagged on for trial cohort. | Does not prove user outcomes or data recoverability. |

### 8.1. Decision Trails Need Evidence, Not Just Signatures

When high-impact decisions need policy sign-off, logging "Approved" alone falls short unless it shows:

- Which **authorized role** approved which decision.
- **Exact version** of content reviewed.
- Conditions or risks accepted vs. still open.
- Effective date and **scope** of approval.
- Whether subsequent edits invalidated the prior approval.

Yet **never force multi-level sign-offs on small low-risk edits**. Match controls to real obligations and risk to avoid pointless queues.

### 8.2. Having Logs Does Not Guarantee Trustworthy Evidence

A record storing only `approved=true` without **who, for what, on which version** explains nothing. Conversely, logs dumping emails, tokens, or full learner records create **privacy hazards**.

Real audit trails require **integrity, read/edit access controls, retention policy, time synchronization, and data minimization**.

## 9. Linking Docs to the Backlog Without Turning Refinement into Essay Writing

### 9.1. PBIs Need Just Enough to Understand and Verify

A concise PBI can carry:

- **User problem or outcome** sought.
- Crucial bounds and constraints.
- Acceptance examples and open questions.
- Links to relevant **decisions and risks**.
- Dependencies and cross-team coordination points.

Avoid detailing every code step inside a PBI before Developers explore. The **Product Backlog is an emergent artifact**, refined just in time.

### 9.2. Example PBI with Balanced Links

```text
PBI-026 — Paid learners open private lessons

Value:
- Eligible learners start studying without support intervention.
- Unauthorized users cannot access private content.

Acceptance criteria:
- Authenticated + valid enrollment + trusted entitlement -> allow.
- Missing entitlement or wrong account -> deny.
- Retries and unconfirmed states handled per policy.

Decisions / constraints:
- RULE-04, ADR-007; protect data and enforce access server-side.

Dependencies:
- Trusted entitlement source, client API contract.

Planned evidence:
- Unit tests for rules; risk-based integration/security tests;
  relevant DoD checks.

Open unknowns:
- Refund and trial-access rules need Product Owner confirmation
  before expanding scope.
```

Listing "open unknowns" is not a PBI flaw; **making uncertainty and its resolver visible** beats silent guessing.

### 9.3. Acceptance Criteria, DoD, and Decisions Play Distinct Roles

| Element | Question | Example |
| --- | --- | --- |
| **Acceptance criteria** | How must this specific item behave? | Without valid entitlement, never return private content. |
| **Definition of Done** | Shared minimum quality bar for a Done Increment? | Integrated, required tests pass, data/access policy met. |
| **ADR / decision** | Why was this structure or rule chosen? | Enforce access server-side rather than UI hiding alone. |
| **Test evidence** | How and when was the system verified? | CI runs, test cases, target environment. |
| **Release record** | What reached which environment or users? | Artifact, deployed changes, flag/cohort scope. |

Never paste the entire DoD into every PBI where copies drift. **Link to the canonical DoD** and note item-specific rules only.

## 10. Traceability in Scrum: Respect Artifacts Without Inventing "Scrum Rules"

**Scrum Guide 2020** defines artifacts and commitments:

| Artifact | Commitment | Value for Transparency |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Clarifies desired future state and ordered product work. |
| **Sprint Backlog** | **Sprint Goal** | Shows Sprint rationale, selected PBIs, and Developers' evolving plan. |
| **Increment** | **Definition of Done** | Makes quality and completion of usable product transparent. |

Scrum provides events for inspection and adaptation. Yet the Scrum Guide **never mandates ADRs, user story templates, traceability matrices, RACI, Confluence, Jira, or specific Markdown folders**.

### 10.1. Multiple Scrum Teams on One Product

When multiple Scrum Teams work on **one product**, the Scrum Guide requires sharing **one Product Goal, one Product Backlog, one Product Owner**, and defining/complying with a **shared Definition of Done**.

Documentation covering permissions, APIs, and data needs **consistent authoritative sources** so teams don't invent conflicting definitions. That does not mean routing every line of code through a central architecture board.

### 10.2. Who Is Accountable for What?

| Accountability / Stakeholder | Contribution to Documentation & Traceability |
| --- | --- |
| **Product Owner** | Accountable for Product Backlog effectiveness and value; clarifies rules/priorities, scopes within authority. |
| **Developers** | Create Increments and uphold DoD; maintain code, tests, contracts, technical decisions, and linked evidence. |
| **Scrum Master** | Helps Scrum Team improve effectiveness and transparency, clears impediments, trims non-value ceremonies. |
| **Security / legal / ops owners** | Supply required controls or approvals under organizational policy and authority. |
| **Stakeholders / learners** | Supply value and hypothesis feedback; never substitute for technical verification. |

Compliance and legal structures vary across companies. **Never assume the Product Owner can waive statutory duties or Developers can drop a safety control.**

### 10.3. Do Not Turn Sprint Review into First-Time Document Sign-Off

An Increment can release before Sprint Review once it meets DoD and applicable release gates. **Sprint Review is not a mandatory release gate** in the Scrum Guide.

Update docs and evidence **as the Increment is built**, rather than assembling approvals, tests, and rationales at Sprint end.

## 11. Keeping Living Documentation Close to Code and Tests

**Living documentation** is created, used, and updated as the system evolves—not written once and abandoned.

### 11.1. Docs-as-Code Is an Option, Not a Requirement for Being Agile

Teams can maintain:

- ADRs and technical guides in **Markdown inside version control**.
- API contracts via **OpenAPI or schemas**.
- Behavioral examples in Gherkin when helpful.
- Architecture diagrams and build/run guides near code, checked with changes.
- Runbooks with clear owners and proper access controls.

Not everything belongs in Git. **Sensitive data specs, contracts, access records, or internal policies** may require controlled repositories with strict access and retention rules.

### 11.2. Workflow Updating Docs Alongside Code

```mermaid
flowchart LR
    A["PBI or new evidence"] --> B["Identify affected docs"]
    B --> C["Update code + tests + contract/ADR as needed"]
    C --> D["Pull request and contextual review"]
    D --> E["Automatable CI checks"]
    E --> F{"Applicable criteria met?"}
    F -->|Not yet| C
    F -->|Yes| G["Merge + link evidence"]
    G --> H["Release record / product telemetry"]
    H --> I["Feedback and review triggers"]
```

Never force the exact same documentation checklist onto every PR. A **risk/change-based checklist** clarifies what to update, allowing justified "N/A" entries.

### 11.3. What Can Automated Checks Verify?

Automation can verify:

- Valid Markdown links and document structure.
- Breaking changes in API schemas against configured rules.
- Whether code snippets compile or pass tests where feasible.
- Whether relevant automated tests ran on the **reviewed commit**.
- Whether release artifacts trace to exact commits and CI runs.
- Whether mandatory config or policy files remain intact.

Yet CI **cannot judge architectural soundness or business policy validity**. Those still require knowledgeable, authorized human reviewers.

### 11.4. Pull Request Prompts Should Be Short and Conditional

Example:

```text
PR checklist — check applicable items only

[ ] New behavior includes acceptance examples and appropriate tests.
[ ] If contract changed, consumers and versioning addressed.
[ ] If a notable decision changed, ADR/decision link updated.
[ ] If data changed, migration/rollback/reconciliation considered.
[ ] If ops affected, dashboards/runbooks updated.
[ ] Zero secrets or unnecessary personal data in PR/logs.
[ ] Linked to PBI/risk and required test evidence.

Mark "N/A" if inapplicable, noting rationale when significant.
```

This is an **optional team policy example**, not an official Scrum checklist or compliance standard.

## 12. Versioning, History, and "Sources of Truth"

### 12.1. Avoid Conflicting Copies

A team might simultaneously have:

- A Confluence page saying "trial access enabled."
- A Markdown file saying "trials not supported yet."
- A year-old closed ticket.
- Live code running a third rule entirely.

More docs **do not automatically create transparency**. Define **which source is authoritative** per information type.

Example:

| Information | Candidate Authoritative Source | Links to Maintain |
| --- | --- | --- |
| Product work order | Product Backlog managed by the PO. | Product Goal, PBIs, feedback. |
| Active business rules | Confirmed domain/decision docs and acceptance examples. | PRs, tests, APIs, policies. |
| Active API contracts | Versioned schemas verified against consumers. | Contract tests, releases. |
| Deployed behavior | Running version artifacts/code and telemetry. | Commits, CI, release records. |
| Failure recovery steps | Verified runbooks and data recovery plans. | Dashboards, ops access, drills. |

No single tool serves as "one source of truth for everything." Maintain **authoritative sources by category**, linked cleanly together.

### 12.2. Separate Current Rules from Historical Records

Good documentation shows:

- **Status:** draft, active, superseded, retired.
- **Scope:** which components, versions, clients, or groups it covers.
- **Owner:** who answers questions and owns reviews.
- **Effective date:** crucial for policies, APIs, and runbooks.
- **Superseding link:** pointing to replacement decisions.
- **Evidence links:** tests, releases, or data backing it.

Never wipe history to look "clean," and never force readers to guess between contradictory versions.

### 12.3. Watch Timing Differences Across Execution Stages

A PR merged today might **release** next week; a feature flag might turn on for one small cohort before wider rollout. Saying "the rule is in production" requires verifying:

- Which artifact/build?
- Which environment/region?
- Which feature flag and cohort?
- What timestamp?
- Which release record and required approval?
- Which post-deploy verification checks passed?

That is why **traceability must not stop at the commit**.

## 13. APIs, Schemas, and Data: Where Docs Protect Compatibility

Internal code edits are often easy to reverse; once real data and external consumers exist, decisions carry heavier stakes.

### 13.1. Example: From Boolean to Learning Status

Legacy schema:

```text
lesson_progress.completed : boolean
```

New requirement:

```text
lesson_progress.status : NOT_STARTED | IN_PROGRESS | COMPLETED
```

When legacy rows store `completed=false`, you **cannot reliably infer** whether a learner never started or started without finishing. A good decision record captures:

- Whether secondary data sources can disambiguate.
- Migration mapping rules confirmed by an authorized owner.
- Safe representation of **insufficiently known** state.
- Impact on clients, APIs, and read/write permissions.
- Migration tests and data reconciliation checks.
- Behavior if application code rolls back after DB changes.

### 13.2. Expand–Migrate–Contract Reduces Risk

Common transition sequence:

1. **Expand:** Add new structure while keeping legacy paths compatible for an agreed window.
2. **Migrate:** Backfill/transform data; log reconciliation counts and unknowns.
3. **Switch:** Move consumers/producers to new reads and writes; monitor mismatches.
4. **Contract:** Drop legacy paths only after consumers migrate and recovery checks pass.

```mermaid
flowchart LR
    A["completed (legacy)"] --> B["completed + status (compatible)"]
    B --> C["Migrate + reconcile"]
    C --> D["Read/write under new rules"]
    D --> E["Remove legacy safely"]
    B -.-> X["ADR and transition plan"]
    C -.-> Y["Migration/test evidence"]
    D -.-> Z["Release + consumer compatibility"]
```

Document **gate criteria between phases**, not merely the new column name. A technically successful schema migration can still cause **valid data loss**.

### 13.3. Code Rollback Does Not Equal Data Rollback

Once new code writes states old code cannot parse, reverting code alone can crash the app or misinterpret data.

Decision records and release plans should cover:

- Can legacy code safely read new rows?
- Are there non-DB side effects?
- Can we roll forward or toggle off safely?
- If data repair is needed, what is the trusted recovery source?
- Who holds authority to execute and verify recovery?
- How must affected users be notified based on impact?

Never treat the word "rollback" as a blanket safety net for irreversible data edits.

## 14. Governance, Compliance, and Evidence: Clarify What Is Truly Mandatory

**Governance** covers how an organization sets goals, delegates decision rights, manages risk, enforces controls, and maintains accountability.

**Compliance** covers **specific** obligations from laws, contracts, adopted standards, or active internal policies.

They intersect yet **must not be conflated**. Good documentation may go beyond legal minimums to aid teamwork; conversely, a massive document still fails compliance if it lacks valid evidence.

### 14.1. Turn Governance Requirements into Verifiable Conditions

Suppose an organization sets an illustrative policy:

> "Changes affecting private content access must undergo appropriate review and hold test evidence before release."

To operationalize, clarify:

| Dimension | Details to Confirm |
| --- | --- |
| **Scope** | Which endpoints, data, and actions count as "private content access"? |
| **Decision authority** | Which role must review or approve under real policy? |
| **Evidence** | Which PR reviews, auth tests, CI runs, and artifacts suffice? |
| **Timing** | Required before merge, before release, or at another gate? |
| **Exceptions** | For urgent production fixes, what valid emergency path applies? |
| **Retention** | Where is evidence stored, for how long, and who may view it? |
| **Verification** | How do we prove the shipped binary used the reviewed code/tests? |

Never treat this example as statutory law. **Confirm real obligations within each organization's legal and regulatory context.**

### 14.2. Illustrative Control and Evidence Matrix

| Illustrative Constraint | Decision / Behavior | Candidate Evidence | Authority Per Delegation |
| --- | --- | --- | --- |
| Enforce access server-side. | ADR-007, RULE-04, PBI-026. | Auth tests, PR review, release artifact. | Delegated technical/security owner. |
| Preserve data integrity on edits. | Migration ADR and transition plan. | Migration tests, reconciliation, restore tests if needed. | Data / operations owner. |
| Keep sensitive data out of logs. | Telemetry policy. | Code review, log config, sample log checks. | Security / privacy owner. |
| Recoverable rollouts. | Release plan and runbook. | Drills, compatibility checks, post-deploy checks. | Authorized ops owner. |

**Chosen evidence must genuinely prove the control.** Two PR approvals do not prove a migration is safe if neither reviewer checked the transformation logic.

### 14.3. Avoid Two Kinds of Fake Controls

**Type 1 — "Signatures are enough."** Design approved, yet code changed afterward, tests never ran, or a different version shipped.

**Type 2 — "Green pipeline is enough."** Automated checks pass, yet nobody confirmed refund policies, permissions, or legal impacts tools cannot infer.

Combine **automated checks with human judgment at key risk points** rather than choosing either extreme.

## 15. Security, Privacy, and Access Control for Documentation

Richly linked traceability systems can easily **leak sensitive data** if careless.

### 15.1. Never Use Real User Data Just for "Pretty Evidence"

Prefer **synthetic data** in examples and tests. Never casually copy:

- Learner emails, phone numbers, or personal identifiers.
- Access tokens, refresh tokens, passwords, or API secrets.
- Sensitive payment details.
- Full personal learning histories.
- Restricted lesson content or confidential contract texts.

If real personal data is genuinely required for an authorized investigation, enforce **strict access controls, purpose limits, safeguards, and retention expiry**.

### 15.2. Read, Edit, Approve, and Delete Rights May Differ

Example:

| Document Type | Likely Readers | Edit / Approval Rights to Consider |
| --- | --- | --- |
| Public user guides | Learners and support. | Authorized product/content editors. |
| Internal API contracts | Providers, consumers, testers. | Review on compatibility-affecting changes. |
| Access-control ADRs | Developers and relevant owners. | Delegated decision approvers. |
| Incident records with sensitive data | Authorized responders on need-to-know basis. | Restricted read/edit; protect evidence per policy. |
| Audit or contract reports | Permitted roles only. | Retention and sign-off per real obligations. |

**Never make all ADRs or incident logs public internally** just for "transparency." Internal transparency requires **access control and data minimization**.

### 15.3. Never Keep Data Forever "Just for Traceability"

Retention periods must match **purpose, obligations, and real policy**. Some records require long retention; logs carrying privacy risk or high cost need bounded lifetimes.

Distinguish **keeping architectural decisions and technical rationale** from **keeping raw user-identifying logs**. Long-lived ADR history does not require keeping raw requests containing personal data.

## 16. Release, Operations, and Recovery Documentation

Good technical decisions cannot stay buried in code; operators need them **at deployment and incident time**.

### 16.1. Useful Release Records

Illustrative release record:

```text
REL-2.6 — Paid Lesson Access Rules

Artifact / build: [verified build identifier]
Code source: [commit / tag / related PRs]
Scope: paid courses; planned customer/cohort enablement
Decisions: ADR-007 and active related decisions
Evidence: applicable integration/security/contract test runs
Data / API: changes and legacy-client compatibility status
Go / pause criteria: agreed signals and guardrails
Runbook: link to mitigation, rollback/roll-forward, contacts
Approval authority: recorded per org policy if applicable
Post-release outcome: actual timestamp and observed signals
```

Never pre-write "released successfully" **before deployment**. Separate **planned rollout** from **actual observed facts**.

### 16.2. Runbooks Must Answer "What Do We Do When It Breaks?"

A runbook for lesson-access failures should cover:

1. How to detect unauthorized access or wrongful denials.
2. Exact dashboards, logs, traces, and version segments to check.
3. Who holds authority to **halt rollout** and how to reach them.
4. Safe steps to toggle flags, roll back code, or degrade gracefully.
5. How to check data and side effects; whether data repair is needed.
6. How to verify **authorized users succeed and unauthorized users fail**.
7. Incident logging and communication criteria.
8. Linking incidents back to **PBIs, ADRs, and tests** needing improvement.

An untested, un-drilled runbook quickly goes stale. Assign an **owner and review triggers**, not just a static file.

### 16.3. Postmortems Enrich Traceability

When a release causes an incident, the incident record reveals:

- Which ADR assumptions proved wrong or incomplete?
- Which acceptance criteria missed real behavior?
- Which tests lacked concurrency or data cases?
- Did the release plan miss recovery paths?
- Did monitoring detect issues fast enough?
- Which decision records need **superseding** or updating?

Blameless reviews gather **facts and systemic fixes**, while keeping accountability for verifying preventive actions.

## 17. End-to-End Scenario: Evolving Access Rules Over Three Sprints

Tracking a fictionalized three-Sprint timeline shows how **docs and traceability evolve with each change** rather than piling up at the end.

### 17.1. Sprint S1 — Free Courses

**Agreed behavior:**

- Authenticated learners with `ACTIVE` enrollment open private lessons.
- Unenrolled users or wrong accounts are denied.
- No payment checks exist in this initial slice.

**Just-enough docs and evidence:**

| Item | Illustrative Storage |
| --- | --- |
| Value goal | GOAL-01 in Product Backlog. |
| PBI & acceptance examples | PBI-011 with valid, wrong-identity, and canceled examples. |
| Verification | Unit + integration access tests. |
| Code | Pull request linked to PBI-011. |
| Quality | Evidence PBI meets DoD; never Done if access checks lag. |
| Release | Versioned release record once actually deployed/released. |

No need to build a generic policy engine or 50-page manual for permission tiers that do not exist yet.

### 17.2. Sprint S2 — Paid Courses

**New information:** Product Owner confirms paid courses require payment entitlement verified from a trusted source.

The team:

1. Clarifies **rules and exceptions** (never guessing refunds/trials).
2. Writes **ADR-007** because this sets a cross-component trust boundary.
3. Creates PBI-026 with acceptance criteria and unauthorized-access tests.
4. Implements the small change while preserving free-course regressions.
5. Updates API docs if contracts change; otherwise notes unaffected scope.
6. Attaches CI evidence to the integrated commit and links the release.
7. Monitors access signals and data errors post-enablement.

Documentation updates happen **inside the flow of work**, not rewritten afterward.

### 17.3. Sprint S3 — Trials and Policy Updates

**New information:** Product Owner confirms timeboxed trial access is needed.

The team spots that ADR-007 covers two tiers and **misses trial logic**. Rather than editing history to look omniscient, they:

- Create a **new decision** or update rules preserving clear history.
- Note what stays valid from ADR-007: **server-side checks and never trusting clients**.
- Detail what expands: entitlement types and expiry windows.
- Add scenarios for **expiry, clock skew, and invalid accounts**.
- Link the decision, PBIs, tests, and versions.
- Monitor rollout and review incidents/feedback.

Changing requirements do not prove old decisions were mistakes. **Design and docs evolve as new facts arrive.**

### 17.4. Chronological Traceability Table

| Milestone | New Context | Active Decisions | Code / Tests / Release to Trace | Review Trigger |
| --- | --- | --- | --- | --- |
| **S1** | Free courses only. | Valid enrollment opens private lessons. | PBI-011, access tests, related release. | When new access tiers emerge. |
| **S2** | Paid courses added. | ADR-007: server-side checks from trusted source. | PBI-026, integration/security tests, PR-184, REL-2.6. | When entitlement policy shifts. |
| **S3** | Trial access launched. | Preserve trust boundary; extend entitlement model per new decision. | Linked new PBIs, tests, release. | Expiry, revocation, error monitoring. |

**This table illustrates link structure**, never replacing verification of running code and deployed versions.

## 18. Building a Minimal, Discoverable Documentation Set

If a team currently **lacks reliable docs**, never kick off by spending a Sprint rewriting all legacy history. Start with a **narrow, high-value scope**.

### 18.1. Reference Content Organization

```text
Product docs (managed source):
- Product Goal and current value hypotheses
- Core domain rules, acceptance examples
- Links to Product Backlog, feedback, and outcomes

Technical docs (near code or access-controlled space):
- ADRs / decision log and statuses
- API / event / schema contracts
- Essential build / test / CI guides
- Boundary and data-source-of-truth diagrams

Operational docs:
- Release records, rollout / rollback / roll-forward plans
- Runbooks, dashboards, alerts, contacts
- Backup / restore plans and drill notes

Quality / governance evidence:
- Test results, reviews, applicable approvals
- Traceability to deployed and released artifacts
- Audit records per obligations and access rules

Links:
- Stable PBI, ADR, PR, test, release, and incident IDs
```

This is **not a rigid folder mandate for this lesson or real projects**. It shows how to **group knowledge cleanly**, keeping sensitive data separate from general docs.

### 18.2. "One Authoritative Source Per Topic" Still Allows Cross-Linking

Many PBIs can link to one ADR **without duplicating its full text**. If summaries appear elsewhere, cite **the source and active status** so readers know where truth lives.

### 18.3. Create an Entry Point for Newcomers

A short onboarding index should answer in minutes:

- Current Product Goal and value owner?
- How to run tests and read DoD?
- Key systems, APIs, and data sources of truth?
- Where active ADRs live?
- Where runbooks sit for access bugs or data loss?
- How to trace which release contains a PBI?

If **newcomers keep interrupting teammates with the same questions**, docs lack discoverability.

## 19. Measuring Documentation and Traceability Health Without Page-Count Games

Measure whether **teams decide and change software more safely**, not how many Markdown files exist.

### 19.1. Useful Health Signals

| Lens | Question | Candidate Signal |
| --- | --- | --- |
| **Discoverability** | Can Developers or responders find right decisions/runbooks? | Time to locate docs during real tasks. |
| **Accuracy & freshness** | Do current docs match running code and APIs? | Count of doc/contract mismatches found; review trigger dates. |
| **Traceability** | Can we trace from requirement/risk to test/release and back? | Spot-check sample of changes for complete critical links. |
| **Upkeep cost** | Do updates create queues or rework? | Doc-review wait time, duplicate conflicting pages. |
| **Quality** | Are documented risks genuinely protected? | Permission/data bugs, compatibility breaks, release incidents. |
| **Recoverability** | Do runbooks and restore plans actually work? | Drill outcomes, missing permissions, recovery times. |
| **Learning value** | Are old decisions revisited when evidence shifts? | Incidents/feedback linked to new ADRs/PBIs. |

### 19.2. A Lean Spot-Check Practice

Periodically pick **a few high-risk changes** and ask someone uninvolved to locate:

1. Why was the change chosen?
2. Who confirmed critical decisions?
3. What rule is active now?
4. Which code, tests, artifacts, and releases connect?
5. Which dashboards and runbooks apply on failure?
6. When is the decision scheduled for review?

If locating this takes too long, fix **missing links or authoritative sources** instead of asking everyone to write longer pages.

### 19.3. Beware "100% of Tickets Must Have an ADR" KPIs

Not every ticket warrants an ADR. Forcing 100% creates hundreds of trivial ADRs that bury important decisions.

Similarly, tracking "docs touched recently" invites **empty timestamp edits** to game metrics.

**Measure real decision support**, not cosmetic signals.

## 20. Common Misconceptions and Mistakes

### 20.1. "Agile Doesn't Need Documentation"

False. Agile prioritizes working software over comprehensive documentation, **never rejecting valuable documentation**—especially for permissions, data, contracts, operations, and hard-to-reverse decisions.

**Fix:** Record **what others need to operate, verify, and change safely**.

### 20.2. "More Pages and Signatures Mean Stronger Control"

Not necessarily. Thick binders and sign-offs can stay completely disconnected from **code versions, test proof, and user outcomes**.

**Fix:** Trace concrete obligations to decisions and evidence; eliminate duplicate copies.

### 20.3. "Code Is the Single Source of Truth for Every Decision"

Code shows **how the system runs today**, not why one option beat another, what residual risks were accepted, who approved it, or agreed domain policy.

**Fix:** Write ADRs/decision records for notable choices, linked to code and tests.

### 20.4. "Every Change Needs Its Own ADR"

Overkill. Renaming local variables rarely warrants a decision doc.

**Fix:** Trigger ADRs by **impact, blast radius, and reversal cost**.

### 20.5. "Having a Traceability Matrix Means All Requirements Are Met"

Insufficient. Links can point to disabled tests, unshipped code, or misunderstood rules.

**Fix:** Verify **evidence quality and real behavior**, not filled spreadsheet cells.

### 20.6. "Approved Designs Cannot Change"

Wrong in adaptive settings. Decisions carry **statuses, review triggers, and superseding history**; evidence-backed updates preserve control.

**Fix:** Create a new/superseding ADR explaining new context and re-verifying risk.

### 20.7. "Just Update Docs at Release End"

Causes stale docs, lost context, and painful end-of-cycle writing sprints.

**Fix:** Update impacted docs **alongside the PR/PBI**, automating where helpful.

### 20.8. "Green CI Means All Governance Duties Are Met"

CI verifies **what was automated and executed**. It cannot infer all legal, contractual, or business trade-offs.

**Fix:** Pair automation with human review and authority **at key risk points**.

### 20.9. "Putting a Commit Hash in a Ticket Equals Full Traceability"

Commits omit rationale, tests, releases, and outcomes—and might not even be deployed.

**Fix:** Link purposefully to needed evidence rather than stopping at a commit hash.

### 20.10. "Decision Logs and Audit Logs Are Identical"

False. Decision logs explain **why**; audit logs record **actual runtime actions/events** per policy.

**Fix:** Maintain both appropriately with proper access and retention rules.

### 20.11. "Log as Much Learner Data as Possible for Traceability"

Dangerous. Logs, screenshots, and test captures easily leak personal data or secrets.

**Fix:** Use synthetic data, controlled correlation IDs, and data minimization/retention rules.

### 20.12. "We Have Backups, So We Don't Need Runbooks or Drills"

Backups alone never prove **restorability** or post-restore data integrity.

**Fix:** Maintain runbooks, run restore tests, and verify RTO/RPO against real risks.

### 20.13. "Current Docs and Decision History Can Overwrite Each Other"

Overwriting erases why and when older policies applied.

**Fix:** Separate **active authoritative docs** from **superseded records**, keeping history linked.

### 20.14. "Using the Same Tool Means Every Team Shares the Same Meaning"

Fields like `status` or `Done` often mean different things across teams in the same tracker.

**Fix:** Align **definitions, DoD, contracts, and shared verification bars**.

### 20.15. "Updating Docs Is Solely One Tech Writer's Job"

Coordinators can curate doc systems, yet decision-makers and implementers must **ensure technical accuracy**.

**Fix:** Tie doc updates to **the people and PRs creating the change**, backed by review.

### 20.16. "Complete Docs Equal Delivered Value"

No. Docs support working software, quality, changeability, and governance; they **never replace useful Increments or user feedback**.

**Fix:** Pair docs with tests, releases, and outcomes; never judge success by file counts.

## 21. Practice Exercises

### Exercise A — Classify Documentation by Risk

A team faces six changes:

1. Rename internal helper `getP` to `getProgress`.
2. Add timeboxed trial access to paid courses.
3. Delete an API field still read by older mobile clients.
4. Change retention rules for logs holding user details.
5. Fix a UI CSS misalignment on one button label.
6. Change the progress-data recovery strategy.

Build a table listing **risk, reversibility, needed docs/evidence, required reviewers, and review triggers**.

**Guidance:** (1) and (5) generally need only PRs and targeted tests; (2), (3), (4), and (6) likely require decision records and data/permission/contract impact analysis. Never invent legal rules without checking active policy.

### Exercise B — Draw a Bidirectional Traceability Chain

Use the rule:

> "Unauthorized users must not view private lesson content even if they have the direct URL."

Create nodes for:

- Product Goal.
- Rule and at least two business examples.
- PBI and a decision record if warranted.
- API or code layer enforcing access.
- Unit, integration, and security tests.
- Release version and production verification method.
- Feedback or incident prompting decision review.

Then trace **from requirement to release** and **from a production bug back to the original decision**. Identify one weak link and how to harden it.

### Exercise C — Write an ADR with Trade-Offs

Context: lesson access could be checked in the frontend or on the server.

Draft a short ADR with:

1. Title, status, context, and risks.
2. At least **two options** with pros/cons.
3. Decision and **rationale**.
4. Consequences, limits, and residual controls.
5. Links to PBI, contract, and tests.
6. Review triggers when adding trial or organization access.

**Hint:** Never trust payment or identity flags sent by the client alone; enforce checks at the trust boundary.

### Exercise D — Separate Decision Log, Git, and Audit Log

You receive these questions:

- "Why did we keep legacy API compatibility for one more phase?"
- "Which pull request implemented `progressStatus`?"
- "Which cohort received v2.6?"
- "Who changed an account's permissions in live production?"
- "Which build ran the migration test suite?"
- "What condition triggered superseding the data ADR?"

Map each to **ADR, PR/Git, release record, audit log, CI evidence**, or a combination. Note the limit of relying on any single source alone.

### Exercise E — Build a Constraint and Evidence Matrix

Assume an *organizationally confirmed* internal policy requires access-control changes to pass review and tests prior to rollout.

Build the table:

| Control | Scope | Authorized Role | Evidence | When Required | Where Stored |
| --- | --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... | ... |

Then explain:

- Why "Approved" without version identification is insufficient?
- Why green tests do not replace business decisions?
- How to avoid copying identical test proof manually across CI, PRs, and docs?
- For an urgent hotfix, **who holds authority to invoke emergency exceptions**?

**Hint:** Never invent statutes; apply only the confirmed policy premise given.

### Exercise F — Design a Traceable Migration

Legacy stores `completed: boolean`; new design needs `NOT_STARTED`, `IN_PROGRESS`, `COMPLETED`.

1. Explain why `completed=false` **cannot** map cleanly to a single new status.
2. Write a **data conversion decision** noting open unknowns.
3. Outline **expand–migrate–contract** steps covering legacy consumers.
4. Identify key tests and reconciliation checks.
5. Define step-transition proof and rollback/roll-forward authority.
6. Link PBI, ADR, PR, migration evidence, and release.

### Exercise G — Fix Stale Documentation

A team discovers:

- An ADR states the new version **does not support trial access**.
- The Product Backlog shows a trial PBI marked Done.
- API docs list `trialAccess` without naming an approver.
- Production logs show some trial requests denied.
- Nobody knows which version turned the feature on.

List **what cannot yet be concluded**, evidence sources to check, steps to determine **which rule is currently active**, docs needing fixes, and how to prevent recurrence.

**Hint:** Never assume either the ADR or production is wrong solely from doc conflict; inspect versions, cohorts, active decisions, and runtime behavior.

### Exercise H — Start Just-Enough Docs-as-Code

A team with sparse docs wants to start over two Sprints. Design a small trial:

- Pick **one high-value decision category** for ADRs.
- Agree on PBI–PR–test ID linking.
- Pick one automatable CI check.
- Define owners, review rights, and **doc update triggers**.
- Measure baseline time to locate decisions/contracts.
- Track **outcome signals and upkeep cost**.
- Set a checkpoint to keep, tweak, or stop.

**Guidance:** Never build a whole new portal when missing only a few critical links.

### Exercise I — Handle Security and Privacy in Traceability

An incident ticket contains screenshots with learner emails, request access tokens, and real progress records. The team plans to post it in a company-wide public channel.

1. Identify details that **must not be broadly shared**.
2. Explain how to **redact or mask**, preserving investigative facts without leaking secrets.
3. Define access controls and trusted data sources.
4. Separate incident response rationale from actual audit trails.
5. Outline retention and sharing controls per policy.
6. List items to verify with security/privacy owners.

### Exercise J — Write an Honest Status Report for Stakeholders

After an access change, the team says:

> "We have an ADR, two approvals, 25 passing tests, and merged to main; so releasing is guaranteed safe."

Rewrite into **6–8 sentences** stating:

- Existing evidence.
- What remains unproven regarding artifact, deployment, and cohort.
- Required user-behavior and access checks.
- Monitoring, halt-rollout, or recovery plans.
- Decisions still pending risk or authority.
- How post-release feedback will update decisions.

### Exercise K — Assess Ceremonial Documentation

A team owns 300 pages of specs. New hires still take a week to find who owns access policies, while most API docs are stale and unlinked to tests.

Answer:

1. Does "lots of docs = un-Agile" follow automatically? Why or why not?
2. Which three doc types should prioritize **establishing current authoritative sources**?
3. How to **cut duplication** without losing vital evidence?
4. How should **discoverability, freshness, and upkeep cost** be measured?
5. Propose a one- or two-Sprint experiment instead of rewriting 300 pages upfront.

### Self-Assessment Checklist

| Question | Sign of Solid Understanding |
| --- | --- |
| Does Agile discard documentation? | No; prioritizes working software while keeping needed knowledge, controls, and evidence. |
| What sizes "just-enough" docs? | Risk, audience, lifecycle, and real obligations. |
| What is bidirectional traceability? | Tracing from needs to code/tests/releases and from changes/incidents back to rationale. |
| How does an ADR differ from an audit log? | ADRs explain why; audit logs capture controlled runtime events/actions. |
| Are PR links and green CI always enough? | Not necessarily; check behavior, exact version, release scope, and un-tested risks. |
| How should obsolete decisions be handled? | Preserve history, mark superseded, link to replacement. |
| DoD vs. acceptance criteria? | Increment-wide quality bar vs. PBI-specific behavior. |
| Is docs-as-code mandatory? | No; optional practice chosen per team tools and data access rules. |
| How to keep schema changes traceable? | Capture rationale, migration rules, tests, reconciliation, compatibility, and step gates. |
| May docs store all raw learner data? | No; minimize data, enforce access controls, and follow retention policy. |
| How should docs be evaluated? | Support for safe decisions, discoverability, verification, and change—never page counts. |

## 22. Core Takeaways

1. **Essential documentation** is discoverable, actively used knowledge aligned with the evolving product—never bulk pages for their own sake.
2. **Agile values working software over comprehensive documentation**, yet never waives access, data, security, operational constraints, or real obligations.
3. **Just-enough docs follow risk**: small reversible edits need only PRs/tests; high-impact data/API/access changes warrant ADRs, transition plans, and dedicated proof.
4. **Decision traceability** links needs, rules, choices, PBIs, code, tests, Increments, releases, and feedback **bidirectionally**.
5. **ADRs capture context and rationale**, complementing—not replacing—Git/PR history, CI runs, release records, and audit logs.
6. **Never rewrite history to hide evolved choices**: use statuses, history, and superseding links to reflect evidence-driven evolution.
7. **Product Goal, Product Backlog, Sprint Backlog, Increment, and DoD** anchor Scrum transparency; Scrum never mandates one ADR template or matrix.
8. **Living documentation / docs-as-code** curbs drift by pairing doc updates with PRs, contract tests, and CI; automation never replaces domain judgment.
9. **Data and APIs need compatibility, migration, and recovery plans**, because code rollback never automatically restores mutated data.
10. **Governance and compliance** translate into clear decision rights, verifiable conditions, and real evidence—not rubber-stamp approvals.
11. **Traceability must guard sensitive data**: keep secrets out, avoid unnecessary PII logging, and enforce retention bounds.
12. **Judge docs by real impact**: newcomers find answers, teams understand decisions, compatibility bugs drop, and incidents resolve faster—not page counts, ADR counts, or form completion rates.

Before closing a major change, ask:

> **"Months from now when modifying or accounting for this choice, can someone trace why we picked it, where its behavior was verified, which release shipped it, and what triggers require revisiting it?"**

## References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — value of working software, documentation, collaboration, and responding to change.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Goal, Product Backlog, Sprint Goal, Sprint Backlog, Increment, Definition of Done, and Scrum Team accountabilities.
- [ADR GitHub Organization](https://adr.github.io/) — community and resources on Architecture Decision Records and concise decision capture.
- Michael Nygard, [Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions) — capturing context, decision, and consequences.
- Martin Fowler, [Evolutionary Database Design](https://martinfowler.com/articles/evodb.html) — controlled schema evolution and compatibility practices.
- Martin Fowler, [Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration and early test feedback.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — structured API contracts; pair with business semantics and versioning.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/) — expressing business examples in Given–When–Then.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — reference for defining and verifying application security controls.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/Projects/ssdf) — reference for risk management and secure development; applicability depends on real scope.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — workflows, flow metrics, and evidence-based improvement.
