# Retaining Knowledge to Support New Members and Absent Teammates

An Agile team building a workshop registration platform has members across multiple locations and time zones. The person who best understands the final-seat reservation logic is about to take two weeks of leave. Right then, a new Developer joins, the registration system shows a bug where "confirmed yet still shows seats open," and the Product Owner needs to shift priorities. Everyone knows important discussions happened before, yet information sits scattered across private DMs, undocumented calls, outdated links, and one person's memory.

The problem is not merely **a lack of documentation**. The team lacks **findable, trustworthy, actionable context transfer**. A long document that is stale or unfindable helps newcomers no more than no document at all. Conversely, a concise set of guides, reasoned decisions, system maps, and regularly tested incident runbooks dramatically cuts reliance on single individuals.

Within the **Distributed Teams** chapter of **AGILE_DEVELOPMENT**, this lesson covers how to **retain and maintain knowledge as part of the Agile workflow**. The aim is not writing an encyclopedic wiki, but ensuring **critical knowledge can be found, understood, verified, and used to keep delivering incremental value**, even when original authors are offline or away.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **tacit knowledge, explicit knowledge, and practice-verified knowledge** in distributed teams.
2. Spot risks when decisions, operational steps, or product context reside only in one person's chats or calls.
3. Organize an **easy-to-find entry point** so newcomers identify the right docs, environments, owners, and contact paths.
4. Know when to use **READMEs, getting-started guides, system diagrams, ADRs, runbooks, decision logs, FAQs, and handoff notes**.
5. Write an asynchronous handoff enabling an absent teammate to return smoothly or a backup to continue safely.
6. Tie knowledge updates to **user stories, the Product Backlog, Definition of Done, or appropriate completion policies** without creating bureaucracy.
7. Design **ownership, review triggers, versioning, and change notifications** to prevent stale docs.
8. Protect sensitive information, manage access permissions, and respect teammates' leave and off-hours.
9. Run small trials to test whether knowledge genuinely aids onboarding, cuts waiting, and sustains quality.

## 2. Why Does Knowledge Slip Away in Distributed Teams?

In co-located rooms, someone leans over to ask a neighbor. Remotely, differences in **time zones, schedules, languages, connectivity, and meeting attendance** can turn "who knows this?" into hours or days of delay.

Common scenarios:

- **Context holder is asleep:** an API change was agreed in a call in another time zone.
- **Member on leave:** nobody knows why a transaction requires a specific data constraint.
- **Newcomer onboarding:** dozens of docs exist with no clue which page to start on.
- **Fast product shifts:** backlog priorities changed while onboarding notes stayed stale.
- **Fragmented channels:** design rationale in chat, code in Git, deploy steps in wiki, bugs in tickets.
- **Access gaps:** the backup knows what to do yet lacks permission to view logs, open runbooks, or run recovery steps.
- **Schedule pressure:** people log "fixed" without capturing repro steps, root cause, or regression tests.

### 2.1. Documentation Eliminates Information Latency, Not Collaboration

Writing docs does not reject **"Individuals and interactions over processes and tools"** in the Agile Manifesto. Well-placed notes **elevate interactions**: teammates read ahead, ask about real ambiguities, and spend live dialogue on new problems rather than re-asking already-answered questions.

**Valuing individuals and interactions** never meant every piece of knowledge must be oral folklore. **Valuing working software** never meant omitting instructions required for others to build, test, or recover the system safely.

### 2.2. Example: Same Question, Two Outcomes

| Practice | Situation When Expert Is Away | Outcome |
|---|---|---|
| Decision only in personal chat | Newcomer asks "why not retry seat reservation?" with nobody able to answer | Waiting or risking unsafe fixes |
| Decision with ADR, tests, code links | Newcomer reads anti-duplicate rationale, sees assumptions and checks | Continues safely and asks targeted follow-ups |
| Deploy steps only in memory | Backup responder does not know when to abort | Elevated release risk |
| Runbook with preconditions, access, impact, rollback | Backup triages safely and knows when to escalate | Controlled response, no guesswork |

## 3. Three Types of Knowledge to Address

### 3.1. Tacit Knowledge

Experience-based judgment: why an approach fails, when to distrust an error pattern, how real users behave. It is hard to capture fully in prose alone.

Example: a seasoned Developer senses duplicate registrations happen when two services check capacity under faulty transaction assumptions.

### 3.2. Explicit Knowledge

Information writable and searchable: architecture decisions, permission policies, business examples, how to run tests, release steps, and ownership contacts.

Example: an ADR documenting the database constraint choice, concurrency test, and review triggers.

### 3.3. Practice-Verified Knowledge

Someone reading a runbook may grasp the text yet **still stumble during a live incident**. Critical knowledge must **be rehearsed in safe environments** via pairing, game days, or supervised drills.

Example: before the primary on-call goes on leave, the backup walks through fault diagnosis in staging, checks permissions, and verifies steps are not outdated.

### 3.4. Do Not Try to Force All Tacit Knowledge into Pages

Design judgment, stakeholder communication, and handling novel situations still rely on:

- Pair programming, reviews, and shadowing.
- Discussions capturing core decisions afterward.
- Rotating tasks carrying manageable risk.
- Feedback after trying real execution.

**A knowledge base is part of a learning system**, not a complete substitute for human experience.

## 4. Five Qualities of Usable Knowledge

A page merely existing is not useful. Evaluate documentation by asking:

| Quality | Check Question | Positive Sign |
|---|---|---|
| **Findable** | Can someone unfamiliar with the author's name find it? | Clear entry point, strong titles, keywords, links from repo/backlog |
| **Trustworthy & contextual** | Which version/environment does this apply to? | Authoritative source, owner, review date, active status |
| **Actionable** | Does the reader know next steps, preconditions, and limits? | Commands, prerequisites, success criteria, warnings, help path |
| **Accessible to readers** | Can newcomers grasp terms, permissions, and context? | Brief explanations, examples, scannable layout, plain language |
| **Maintainable** | When the system evolves, can anyone update it? | Named owner, PR reviews, link checks, review schedule |

### 4.1. Docs Must Answer "Why" and "When," Not Just "What"

A database migration command lacking preconditions **is unsafe**. Newcomers must know:

- Which environment does the command target?
- When must it **never** be run?
- Which permissions, backups, or approvals are required?
- How do we confirm success?
- If it fails, who holds authority to decide recovery?

### 4.2. "More Pages" Is the Wrong Goal

If every PR requires writing three unread pages, docs turn into dead weight and rot. Instead of counting pages, measure **whether people needing knowledge can find accurate answers and execute safely**.

## 5. Mapping Knowledge Flow in an Agile Team

Knowledge emerges from user feedback, backlog discussions, technical choices, testing, and operations. It must flow to where **the next person will look**.

~~~mermaid
flowchart TD
    A["User needs / Product Backlog"] --> B["Discussions & acceptance examples"]
    B --> C["Architecture decisions, business rules"]
    C --> D["Source code, tests, pipelines"]
    D --> E["Increment / release"]
    E --> F["User, Support & Ops feedback"]
    F --> G["Lessons, ADRs, runbooks, backlog"]
    G --> B
    G --> H["Doc entry point / onboarding guide"]
    H --> I["New member or backup"]
    I --> B
~~~

### 5.1. Do Not Transcribe Every Conversation

Record **conclusions and essential context**:

1. **What was decided?**
2. **Why, and which options were weighed?**
3. **Which conditions/assumptions could change the decision?**
4. **Where does it impact code, tests, operations, or users?**
5. **Who needs to know, and who owns reviewing it?**

Dumping raw chat logs without summaries and back-links forces newcomers **to redo the analysis themselves**.

## 6. Audit Critical Knowledge Before Building a Repository

Do not begin by writing a product "encyclopedia." Start by **checking where newcomers or backups regularly get stuck**.

### 6.1. Audit Questions

- If someone takes two weeks off, **what work grinds to a halt**?
- If an incident hits off-hours, **who knows how to diagnose it**?
- If a new Developer picks up a PBI, **where do they start in the repo**?
- If the Product Owner is out for a day, **are goals, priorities, and acceptance criteria clear**?
- If an architectural choice is questioned, **where are rationale and rejected options**?
- If a partner changes an API, **who tracks dependencies and integration contracts**?
- If CI goes red, **where is how to tell code bugs from infra issues**?
- If users report wrong statuses, **where is how to trace version and logs**?

### 6.2. Knowledge Risk Map

| Area | Critical Knowledge | Risk If Missing | Minimal Useful Artifact |
|---|---|---|---|
| Product | Product Goal, user flows, registration rules | Building wrong behavior | Domain guide with examples |
| Architecture | Service boundaries, data flows, concurrency rules | Breaking structure | High-level diagram + ADRs |
| Development | Build/test commands, environment setup | Newcomers blocked | README and quickstart |
| Testing | Key suites, test data, risk areas | Regressions slip through | Testing guide linking suites |
| Operations | Alerts, diagnostics, recovery, rollback | Slow or harmful response | Scenario-based runbooks |
| Collaboration | Priority deciders, reviewers, backups | Stalled awaiting absentees | Working agreement & ownership |
| Dependencies | Partner API owners, limits, contacts | Integration stalls | Dependency map & contact rules |

### 6.3. Prioritize by Consequence, Not Page Count

If both a data-recovery runbook and a minor UI button doc are missing, prioritize **what could cause harm or block the whole team**. A simple check:

> **"If the sole person knowing this is unreachable tomorrow, what could go wrong?"**

The higher the risk, the stronger the need for **adequate docs, backups, and rehearsal**.

## 7. Pick One Source of Truth and Easy-to-Find Paths

Teams juggle Git, backlog tools, wikis, chat, and ticket trackers. You need not cram everything into **one single app**, yet everyone must know **where each type of info has its official home**.

### 7.1. Understanding "Single Source of Truth"

Information may be **linked or summarized** in several spots while having one managed **authoritative version**.

Examples:

| Information | Suitable Primary Home | Places That Should Link to It |
|---|---|---|
| How to build/test a repo | README or versioned docs with the repo | Onboarding page, tickets |
| Architecture decisions | ADRs in an appropriate doc repo | PRs, system diagrams |
| Product Backlog & priorities | Team's chosen backlog tool | Sprint notes, product page |
| Incidents & response history | Controlled incident/ticket system | Runbooks, Retrospective actions |
| Secrets/sensitive configs | Approved secret manager & governance | Docs explain how to request access, never copy secrets |
| Newcomer onboarding | Easy-to-access doc entry page | Repo, working agreement, support contacts |
| Partner support channels | Maintained responsibility directory | Integration guides and runbooks |

**Source of truth does not mean every doc belongs in Git.** Placement depends on audience, access needs, sensitivity, and org tooling.

### 7.2. Trap of Two "Official" Docs

The wiki says "run JDK 17," while the README says "JDK 21." Newcomers cannot tell which is right. Fix:

1. Verify actual version/toolchain from tested reality.
2. Designate one authoritative home.
3. Other pages **link or summarize with attribution**, avoiding full duplication.
4. Update or notify when key instructions shift.
5. Periodically audit broken links and conflicting pages.

### 7.3. Design Information for Findability

Entry points should answer:

- **Who am I?** Newcomer, backup on-call, tester, Product Owner, support.
- **What do I need to do?** Set up env, grasp system, handle incident, check decisions.
- **Where do I start?** One clear overview page or README.
- **What access do I need?** Safe access-request steps—never secrets.
- **When this page is wrong, whom do I tell?** Owner/group and feedback channel.

## 8. Minimum Documentation Set for Distributed Teams

| Document Type | Primary Readers | Essential Content | When to Create/Update |
|---|---|---|---|
| **README/Quickstart** | Newcomers, supporting Developers | Repo purpose, env setup, build/test, troubleshooting, links | When creating repo or changing run steps |
| **Team working agreement** | Whole team | Overlap hours, contact rules, response targets, urgency, decision channels | When forming team or changing coordination |
| **Product/domain guide** | Newcomers, QA, Product | User goals, glossary, core business rules | When misunderstandings appear or rules shift |
| **Architecture overview** | Developers, reviewers/responders | System boundaries, data, dependencies, core flows | When structure or risks change |
| **ADR** | Designers and maintainers | Decision, context, options, consequences | For hard-to-reverse or high-impact decisions |
| **Runbook** | Operators / backup on-call | Symptoms, checks, allowed steps, permissions, recovery, escalation | For critical operational procedures |
| **Testing guide** | Developers, QA, reviewers | How to run tests, fixtures, envs, high-risk suites | When adding suites or changing verification |
| **Decision/meeting note** | Meeting absentees | Decision, rationale, next steps, owners, deadlines | After discussions producing team-affecting choices |
| **Handoff note** | Backup or returning member | Status, unfinished work, risks, links, priorities | Before leave, on-call rotation, ownership shifts |
| **FAQ/troubleshooting** | People hitting common issues | Symptoms, diagnosis, trusted references | When questions or errors repeat |
| **Onboarding path** | Newcomers and buddies | Learning sequence, permissions, starter exercises, help paths | When onboarding someone or refining feedback |

This is a **menu to pick from by need**, not paperwork mandated every Sprint. Small teams can combine several into a few well-structured pages.

## 9. Onboarding: Self-Service Path Without Isolating Newcomers

Newcomers need more than "reading docs." They need a path from **understanding the product** to **making a safe small change** with proper support.

### 9.1. Useful Onboarding Milestones

| Milestone | What Newcomer Achieves | Practical Evidence |
|---|---|---|
| **Access** | Knows where docs, envs, and help channels live | Finds repo, entry page, access-request path |
| **Context** | Explains Product Goal, users, business flows | Walks through workshop registration journey |
| **Runnable** | Builds/tests in supported environment | Runs sample tests or inspects pipeline |
| **Small change** | Understands contributing, checks, and reviews | Ships a guided change meeting Done policy |
| **Question handling** | Triages bugs/stale docs and asks in right place | Proposes a fix to an outdated guide |
| **Gradual ownership** | Delivers a real slice with feedback | Completes an appropriate PBI and flags risks early |

### 9.2. Sample "Start Here" Page

~~~markdown
# Getting Started with the Workshop Team

## Understand the Product
- Goal: learners discover and register for workshops safely
- Core flow: browse list -> register -> check status
- Business glossary: [Domain guide](./domain-guide.md)

## Working with Code
- JDK/build versions: [Repo README](./README.md)
- Running unit/integration tests: [Testing guide](./testing.md)
- Review and completion norms: [Working agreement](./working-agreement.md)

## When Blocked
- Environment issues: open template issue and ping internal support channel
- Business questions: check with Product Owner / business rep
- Severe incidents: follow approved runbook and incident process

## First Hands-On Tasks
- Run sample test suite in safe environment
- Read one ADR related to your work area
- Deliver one small reviewed change

## If Documentation Is Wrong
- Propose a fix directly in the doc's authoritative source
- If urgent or safety-related, notify through the proper channel
~~~

Paths above are **structural examples**, not claims that such files exist in any concrete repo.

### 9.3. Do Not Turn Onboarding into a "Figure It Out Yourself" Contest

Newcomers still need **buddies, pairing, and scheduled Q&A windows**. Docs should cut repetitive questions—not make newcomers afraid to ask for fear of seeming dependent.

A valuable post-onboarding question:

> "Where did you search over ten minutes without finding an answer? Whom did you have to ask? Which doc said one thing while the real environment did another?"

Those friction points reveal **how to fix the knowledge system**.

## 10. Handoffs When Members Are Absent

Absences vary: planned leave, sudden sick leave, time-zone moves, role transitions, or temporary outages. Each allows **different prep time**, yet teams create resilience by reducing single-person dependencies ahead of time.

### 10.1. Handoff for Planned Absence

Before leaving, the owner clarifies:

1. **Open items** and honest board/backlog state.
2. **Key decisions** made, linking ADRs or decision logs.
3. **Unresolved risks or dependencies**.
4. **Completion criteria** and remaining checks.
5. **Qualified backup person/group** and actual authority.
6. **Events likely while away** such as releases, partner API changes, cert renewals.
7. **Formal contact and escalation rules**, never assuming the person on leave stays available.

### 10.2. Async Handoff Template

~~~text
TITLE: Workshop registration flow handoff
ABSENCE WINDOW: Start date -> end date
RELATED GOAL / SPRINT GOAL:

ACTUAL STATUS:
- PBI A: Done; evidence: <link>
- PBI B: Testing transaction, not Done; PR: <link>
- PBI C: Awaiting PO clarification on cancel rule; backlog: <link>

KEY DECISIONS:
- Anti-overcapacity mechanism: ADR <link>
- Scope-lock conditions: <link>

RISKS AND ITEMS TO WATCH:
- Partner API may change rate limits
- Concurrency tests running on env X
- If p95 spikes abnormally: check runbook <link>

WHO CAN DO WHAT:
- Review data changes: authorized engineering group
- Product Backlog order: PO or proper delegate
- Incident handling: active on-call roster and process

DO NOT DO:
- Do not run production data-fix scripts by guesswork
- Do not merge PBIs failing Done policy

UPON RETURN:
- Review new choices in decision log
- Check ADR/runbook updates and incident status
- Sync with backup on any unclear open threads
~~~

This template is a **communication aid**; never expose names, permissions, or sensitive URLs in open docs. Links must point to properly access-controlled locations.

### 10.3. Unplanned Absences

You cannot demand someone sick or offline suddenly write docs. Teams rely on **pre-built resilience**:

- Boards and PBI statuses updated regularly.
- High-risk decisions already recorded.
- Backups previously reviewed or paired on critical areas.
- Runbooks and environment access paths clearly documented.
- Decision authority and escalation never trapped in one individual.

**Operational continuity during absences is a team property**, not an individual duty to stay online during vacation.

## 11. ADRs: Preserving the Rationale Behind Technical Decisions

An **Architecture Decision Record (ADR)** briefly captures a **major design choice in its specific context**. It shines when original deciders leave or months pass and reasons fade.

### 11.1. When Is an ADR Worth Writing?

- Choosing between options with major data or architectural impact.
- Hard-to-reverse choices or ones newcomers will question.
- Accepting a risky trade-off requiring monitoring.
- Changing contracts, storage models, or consistency guarantees.
- Multiple viewpoints existed and the team must remember **why one won**.

Do not write ADRs for variable renames or minor implementation tweaks.

### 11.2. Illustrative ADR Example

~~~markdown
# ADR-007: Preventing over-capacity workshop confirmations

Status: Accepted
Decision date: YYYY-MM-DD
Owner: Registration flow dev group
Related: Workshop registration story, concurrency tests, DB schema

## Context
Two learners may register nearly simultaneously when one seat remains.
Checking capacity only in app code before separate writes risks
confirming more learners than workshop capacity.

## Decision
Seat confirmation must be enforced via appropriate database
transaction/constraint mechanisms and verified with integration tests
against real storage behavior.

## Options Considered
- UI-only check: rejected; provides zero concurrency safety.
- App-memory check only: insufficient across multiple instances.
- Data-source transaction/constraint: selected after verification.

## Consequences and Risks
- Requires concurrency testing, error handling, controlled retries.
- Monitor performance impact under realistic load.

## Review Triggers
- Storage engine or registration model changes.
- Operational metrics show lock contention above acceptable bounds.

## Evidence / Links
- Design doc: <link>
- Integration tests: <link>
- Data investigation runbook: <link>
~~~

**This is conceptual reasoning**, not proof any specific DB feature automatically covers every case. Real implementation must pick transaction/constraint mechanisms suited to the actual stack and verify accordingly.

### 11.3. Do Not Edit Old ADRs to "Pretend Always Right"

When a choice changes, write a new ADR marking **supersedes/superseded** and link the history. Readers need to know **what held true when**, rather than erasing past context.

## 12. Runbooks: Turning Operational Knowledge into Controlled Action

Runbooks guide **diagnosing and handling concrete operational situations**. They are not raw dumps of every terminal command ever typed.

### 12.1. What Belongs in a Runbook?

| Element | Question |
|---|---|
| **Scope** | Which service, environment, and version does it cover? |
| **Triggers** | Which alert, user symptom, or condition points here? |
| **Impact & severity** | Risk of data loss, security breach, or major outage? |
| **Preconditions** | Required permissions, backups, envs, and approvals? |
| **Safe diagnosis** | Read-only dashboards/logs/traces altering zero data? |
| **Permitted actions** | Who may execute which mitigation or recovery steps? |
| **Success criteria** | How to verify system health and data correctness? |
| **Failure fallback** | When to stop, roll back, escalate, or switch to incident channel? |
| **Owner / review date** | Who keeps it current? When was it last verified? |

### 12.2. Sample Runbook for Registration Timeouts

~~~text
TITLE: Investigate rising timeouts on workshop registration API
SCOPE: Registration service, authorized production environment
TRIGGER: Latency alert / user tickets / rising timeout rate

BEFORE EXECUTING:
- Confirm your access permissions and target environment
- Never modify data without an approved plan
- If data integrity/safety is suspected at risk: trigger incident process

NON-DESTRUCTIVE DIAGNOSIS:
1. Check error rate and latency by version / dependency
2. Inspect traces for affected requests
3. Verify transaction state in authoritative data store per allowed access
4. Determine whether duplicate or over-capacity writes are occurring

DECISION BOUNDARIES:
- If risk of corrupted data: alert incident lead; consider pausing rollout
- If dependency degraded: apply pre-approved fallback mechanism
- Never run unreviewed ad-hoc production fix scripts

POST-INTERVENTION VERIFICATION:
- Error rate, timeouts, and registration counts record accurately
- Affected users reviewed for support / reconciliation if needed

ESCALATION / OWNER: Per current on-call rotation
LINKS: Dashboard <link>; ADR <link>; incident policy <link>
LAST VERIFIED: YYYY-MM-DD
~~~

Runbooks deliberately **omit context-free raw data-repair commands**. Production-altering steps require approved procedures rehearsed in safe environments.

### 12.3. Test Runbooks Through Practice

A backup responder should read and answer:

1. Do I know which alert leads me to this runbook?
2. Do I have policy-compliant permission to view dashboards?
3. Can I tell read-only steps from state-changing steps?
4. Do I know when I **must stop**?
5. Can I reach the primary on-call or incident lead?
6. Can I verify business-data consistency afterward?

If any answer is "no," the document cannot yet support safe handoffs.

## 13. Decision Logs and Meeting Notes So Absentees Keep Up

No need to transcribe every minute of a call; capture **impactful decisions and next steps**.

### 13.1. Post-Discussion Record

~~~text
DATE / TOPIC:
GOAL OR QUESTION:
ESSENTIAL CONTEXT:
DECISION:
RATIONALE / EVIDENCE:
OPTIONS NOT CHOSEN:
RISKS AND REVIEW TRIGGERS:
DECISION AUTHORITY:
ACTIONS / OWNERS / MILESTONES:
LINKS TO PRODUCT BACKLOG / ADR / PR:
AUDIENCE TO NOTIFY:
~~~

An absentee should immediately learn:

> **"What did the team decide; why; does it shift my scope or work; what do I do next; whom do I ask if new evidence appears?"**

### 13.2. Never Treat Silence as Absolute Consent

Across time zones, someone not replying quickly might be **asleep, caring for family, lacking access, or on leave**. Never default to "no reply in two hours equals approval" on risky choices.

Instead:

- Define **urgency tiers and realistic response windows** in the working agreement.
- State which decisions **require explicit authorized sign-off**.
- Give fair review windows for non-urgent critique.
- Name backups for decisions needed while someone is away.
- For emergencies, use the **incident workflow**, never endless async polling.

### 13.3. "Logged in Minutes" Differs from "Communicated"

An API decision recorded accurately may still remain unknown to another team. Identify **who is impacted** and notify them via appropriate channels with links to the authoritative source, avoiding contradictory copies.

## 14. Docs-as-Code: Keeping Documentation Moving Alongside Code

**Docs-as-code** manages documentation with familiar engineering practices: version control, reviews, pull requests, automated checks, and timely publication.

### 14.1. Docs Well-Suited Near the Repo

- Build/test commands and toolchain versions.
- API contracts, schemas, and local setup instructions.
- ADRs and core module diagrams.
- Technical conventions or review checklists.
- Version-linked diagnostic guides.
- Sample fixtures and known bug reproductions.

HR permissions, partner legal contracts, or sensitive security incidents may **not belong in a broadly shared code repo**.

### 14.2. Illustrative Structure

~~~text
repo/
  README.md
  docs/
    index.md
    getting-started.md
    domain/
      workshop-registration.md
    architecture/
      overview.md
      adr/
        0007-registration-consistency.md
    testing/
      testing-guide.md
    operations/
      registration-timeout.md
    team/
      working-agreement.md
      handoff-template.md
  src/
  tests/
~~~

This is an **illustrative layout**, not an existing project structure or a mandate that teams use exact folder names.

### 14.3. Review Docs Proportionate to Risk

Renaming a build script may require updating the README in the same PR. Changing a core transaction flow may require updating an ADR, tests, and runbooks. Never demand an ADR for typo fixes.

### 14.4. Automated Checks Have Limits Too

Depending on tooling, teams can automate checking:

- Broken internal links.
- Valid Markdown/YAML syntax.
- Structured headings and tags.
- Page templates requiring owner or status.
- Safe executable command snippets in verification envs.

**A green link checker does not prove content is accurate**, just as a green build does not prove users receive value. Context-aware human reading and real trials remain essential.

## 15. Tying Knowledge Updates to Agile Work

Docs go stale when treated as "spare-time cleanup" disconnected from active development.

### 15.1. Questions During Refinement and Pre-Work

- Which business rule does this PBI alter?
- Will newcomers or backup responders need to know this to act safely?
- Is any ADR or runbook affected?
- Must tests, acceptance examples, or data diagrams update?
- Does this change contact paths or operational permissions?
- Can doc updates ride inside **the same slice** instead of spawning ownerless chores?

### 15.2. Mapping Change Types to Doc Updates

| Change Type | Info to Revisit | Why |
|---|---|---|
| Build command changed | README/quickstart and pipeline | Prevent blocking newcomers |
| API added | Contract, testing guide, usage examples | Consumer teams integrate accurately |
| Registration rules changed | Domain guide, acceptance examples, tests | Avoid inconsistent behavior |
| Transaction model changed | ADR, integration tests, ops notes | Preserve technical rationale and risks |
| Alerts or recovery changed | Runbook, on-call schedule, escalation path | Backups respond safely |
| Operational permissions changed | Access-request guide, threat model, policies | Prevent permission gaps |
| Product Goal or major scope shifted | Product Backlog, stakeholder notices | Returning absentees stay aligned |

### 15.3. Relation to Definition of Done

In Scrum, **Definition of Done (DoD)** defines the required quality state of an Increment. When a change needs operational guidance or doc updates for the product **to be used and maintained safely**, include fitting criteria in DoD or acceptance criteria.

**Never claim the Scrum Guide mandates a separate wiki page for every PBI.** Reasonable documentation scales with risk and need, yet "working software" never excuses omitting essentials required to run, test, or recover.

### 15.4. Docs Can Be Valuable Backlog Items Too

When reducing a big single-person dependency—such as **building a safe registration recovery runbook**—prioritize it as a technical or operational improvement item. Describe the **risk reduced and how to verify it** rather than just "write docs."

## 16. Security, Privacy, and Access in Knowledge Bases

Docs cause real harm if they expose credentials, sensitive topologies, personal data, or privileged workflows. **Findable** never means **everyone may read everything**.

### 16.1. Content Classification by Access Level

| Information Type | Suitable Approach | What to Avoid |
|---|---|---|
| Setup guides & coding conventions | Shared with repo contributors | Pasting tokens or passwords in examples |
| Domain guides & normal business rules | Shared with relevant product group | Exposing real user data in examples |
| Architecture/security-sensitive details | Need-to-know access per policy | Putting sensitive configs on public wikis |
| Credentials, private keys, tokens | Secret managers / approved vaults | Storing in Markdown, issues, or chat |
| Logs, production data | Least privilege, auditing, redaction | Using real user records in open guides |
| Security incidents | Access-restricted storage & process | Sharing sensitive timelines broadly |
| Personal/HR info | Compliant data & labor rules | Leaking private info in onboarding docs |

### 16.2. Document "How to Request Access," Never "Shared Passwords"

A good guide states:

1. Which role needs which permissions?
2. Through which workflow are permissions requested?
3. Who approves and how is access verified?
4. How is access revoked upon role change or departure?
5. For emergencies, what is the organization-approved **break-glass** mechanism?

Never teach shortcuts bypassing access controls just to "onboard fast." Newcomers need **proper individual provisioning**, not shared uncontrolled accounts.

### 16.3. Do Not Assume Meeting Recordings Can Be Shared Broadly

Recordings, transcripts, or AI summaries may contain PII, sensitive incidents, or unverified remarks. Weigh:

- Consent and notices per applicable policy.
- Storage limits and sharing permissions.
- Accuracy checks before treating summaries as official decisions.
- Separating **approved conclusions** from exploratory chatter.
- Keeping sensitive data out of unauthorized tools.

### 16.4. Never Turn Knowledge Bases into Individual Surveillance

The goal is **cutting single-person bottlenecks and lifting collaboration**, not grading who wrote the most pages or logged hours online. Evaluate contributions by **usable knowledge impact**, work context, and efforts unmeasurable by page count.

## 17. Ownership, Versioning, and Review Cadence: Fighting Dead Docs

Huge wikis fail when nobody trusts them because everything is stale. To serve newcomers reliably, docs need **trust-verification mechanics**.

### 17.1. Minimal Useful Metadata

~~~yaml
title: "Guide to investigating registration timeout errors"
owner: "Registration service operations group"
status: "active"
applies_to: "Registration service, currently supported versions"
last_reviewed: "YYYY-MM-DD"
review_trigger:
  - "Registration flow or dependency changes"
  - "After timeout-related incidents"
  - "On-call or escalation workflow changes"
source_of_truth: "Link to official runbook"
~~~

This is an **illustrative metadata sample** for a fictional doc—not lesson YAML and not a request to add fields to module metadata files.

### 17.2. Ownership Is Stewardship, Not One Person Alone

An assigned group or role takes responsibility for:

- Verifying accuracy as the system evolves.
- Handling reader feedback.
- Ensuring appropriate permissions.
- Coordinating reviews upon new decisions.
- Maintaining links to sources of truth.

Critical docs need **backup maintainers** when the primary steward is away. If only one person has edit rights to a runbook, a single point of failure remains.

### 17.3. Two Types of Review Triggers

**Event-driven:**

- API, dependency, architecture, or operational flow changes.
- Incident revealing missing or wrong steps.
- Newcomer reporting quickstart failures.
- Permission processes or tools changing.

**Periodic cadence:**

- Rehearse high-risk runbooks at a sensible frequency.
- Check onboarding pages ahead of new joiner cohorts.
- Audit broken links and high-traffic or high-complaint pages.

No single review interval fits all docs. Production recovery guides need tighter checks than stable conceptual overviews.

### 17.4. Keep Document Status Explicit

Use system labels like **draft, active, deprecated, superseded, archived** so readers know validity. When replacing an ADR, link forward to the new decision; when changing a runbook, notify relevant on-call teams.

**Do not wipe history when conditions change.** Past records explain old incidents or why earlier releases behaved differently.

## 18. Asynchronous Communication: Docs Are Bridges, Not Walls

**Asynchronous communication** lets members collaborate without simultaneous presence—especially vital across time zones or differing focus schedules.

### 18.1. Context-Complete Async Request

Instead of:

> "Can someone look at this bug? Urgent."

A helpful request:

> "Workshop registration on staging times out when two concurrent requests arrive. My goal is ensuring only one user claims the last seat. Redacted logs are at link X, PR Y, and integration test Z. I already tried A/B and haven't isolated which dependency slows down. Need a transaction-experienced reviewer before tomorrow's sync; if production data risk is spotted, trigger the incident channel instead of waiting on this thread."

Strong messages carry:

- **Context:** product, env, version, goal.
- **Current state:** what was tried and observed.
- **Specific ask:** review, decision, or data needed?
- **Primary links:** PR, test, ADR, issue, or runbook.
- **Reasonable urgency:** deadline and consequence if delayed.
- **Escalation path:** when to move to live sync or incident process.

### 18.2. Balancing Async and Sync

| Situation | Async Usually Fits | Consider Live Sync |
|---|---|---|
| Daily progress check-ins | Short board-linked notes | When conflicts need immediate unblocking |
| Routine PR reviews | Contextual comments with fair deadline | After multiple confused comment rounds |
| Clarifying acceptance examples | Annotated docs and open questions | When business ambiguity carries high impact |
| Sharing experiment results | Conclusions, evidence, limits | When picking new strategy among big trade-offs |
| Security or major data incidents | Parallel/post timeline and evidence | Immediate authorized emergency bridge |
| Helping stuck newcomers | Quickstart, issues, FAQ | Short pairing or walkthrough when docs fall short |

**Not everything needs a meeting**, yet never use "async-first" to dodge a quick live talk that breaks an impasse fast.

### 18.3. Never Turn After-Hours Replies into an Obligation

Align on **feasible overlap hours, work-tiered response expectations, right to disconnect, and emergency paths**. People not on call never default to answering routine work pings while asleep or on leave.

## 19. Working Agreements Prevent Knowledge Getting Stuck in One Time Zone

A **working agreement** is a pragmatic collaboration pact, not a rigid code identical across every Agile team.

### 19.1. Topics to Define

| Topic | Question | Policy Example to Discuss |
|---|---|---|
| **Overlap hours** | When are we genuinely online together? | Save shared hours for dialogue; limit off-hours calls |
| **Channels** | What goes to chat, issues, PRs, or docs? | Durable choices recorded after discussions |
| **Response expectations** | How do normal vs. urgent asks differ? | Never treat silence as consent on big decisions |
| **Backups** | Who helps when an owner is out? | Clear backup group/channel and authority |
| **End-of-day handoffs** | What minimum info gets logged? | Status, blockers, next step, links |
| **Reviews** | Who reviews what per policy? | Data-altering changes require qualified review |
| **Incidents** | How do we respond to user-impacting faults? | Incident channel, escalation, runbook |
| **Documentation** | Who updates content and handles errors? | Fix near source and review by risk |

### 19.2. Sample End-of-Shift Update

~~~text
REGISTRATION FLOW UPDATE — YYYY-MM-DD
GOAL TRACKED:

COMPLETED:
- Integration test for standard registration path: <link>

IN PROGRESS / NOT DONE:
- Concurrent request handling: PR <link>
- Transaction test failing on env X, redacted logs: <link>

BLOCKER:
- Need review from data-transaction specialist
- Concerned one transaction path could over-confirm

WHAT NEXT PERSON CAN DO:
- Inspect failing test and check missing lock/constraint step
- If production impact found, trigger incident policy

NEW DECISIONS:
- Feature stays disabled for new cohorts
- Decision record link: <link>

OTHER INFO:
- Relevant owners / authorized team channel
~~~

Keep updates **brief and only when meaningful**. If nothing changed and no decision occurred, simply point to the board to cut noise.

## 20. Sharing Decisions Across Dependent Teams

Distributed teams rarely depend only on one Scrum Team—platform, security, product, operations, vendors, or consumer teams are often involved.

### 20.1. Changes Warranting Targeted Notices

- API contract or data schema changes.
- Authentication/authorization policy shifts.
- Compatibility standards or API deprecation dates.
- Release, alerting, or rollback process updates.
- Vulnerabilities impacting multiple services.
- Product Backlog priority shifts impacting agreed dependencies.
- Operational ownership or on-call rotation transfers.

### 20.2. Example Integration Change Notice

~~~text
SUBJECT: Workshop registration API status change
IMPACT SCOPE: /registrations API and notification service
REASON: Must distinguish "request received" from "seat confirmed"
PLANNED CHANGE: status field and transition conditions
COMPATIBILITY: If breaking, state version/migration plan
ACTION NEEDED FROM RECIPIENTS: Review contract, verify consumer tests
RESPONSE DEADLINE: Per agreement and risk level
LINKS: ADR <link>, contract <link>, PR <link>
COORDINATORS: API-owning team and affected consumers
RISKS / FALLBACK IF UNREADY:
~~~

Notices must **state clearly what recipients must do**, rather than dropping a bare link and assuming integration duty is done.

### 20.3. Do Not Replace Ownership with Mention Lists

Tagging 20 people in chat encourages everyone to assume someone else will handle it. Identify **the accountable responder group and confirmation signal** while avoiding needless approval hoops.

## 21. Verifying the Knowledge Base Through "Reader Tests"

If a newcomer cannot follow a guide, the doc may be missing steps, referencing an old version, or hiding unexplained jargon. Test **usability** with someone lacking full insider context.

### 21.1. Small Onboarding Trial

Suggested steps:

1. Pick a **zero-risk task**, such as building the repo in a test env and running one unit test.
2. Have a newcomer start strictly from the **doc entry point** like a real user.
3. Log where they got stuck, time hunting links, wrong steps, and conflicting pages.
4. Support them when needed—never turn it into a test making newcomers fear asking.
5. Fix the guide together and re-verify in the proper environment.

### 21.2. Backup On-Call Dry Run

In a safe environment:

- Someone who did not write the runbook identifies the trigger alert.
- They locate permitted metrics/logs.
- They separate read-only checks from state-changing actions.
- They state conditions requiring **immediate escalation rather than solo action**.
- They explain safe post-action verification steps.

**Never run "drills" by intentionally breaking production or editing live data without an approved, safe safety plan.**

### 21.3. Tests Diagnose Info Gaps, Not Reader Competence

When newcomers misunderstand a paragraph, **clarify the text or learning path** rather than blaming their skill. Also remember some skills require live coaching; never expect docs to replace mentoring completely.

## 22. Measuring Knowledge Transfer Without Ranking People

Wiki page counts, edit counts, or word counts are **easily gamed proxies**. A 300-page dump often helps less than 15 accurate, findable pages.

### 22.1. Useful Signals

| Question | Possible Evidence | Interpretation Caveat |
|---|---|---|
| Can newcomers find info? | Time to right answer in trials; repeat questions | Varies with task and background |
| Can newcomers land a safe first task? | Build/test, small PR meeting Done with right support | Never use as a newcomer speed KPI |
| Is the team overly reliant on one person? | Active backups, cross-reviews, rehearsed runbooks | Do not merely count "two names in a table" |
| Are runbooks still accurate? | Drill runs catching wrong steps or permissions | One successful drill does not cover every failure |
| Are decisions retrievable? | Trials tracing ADRs/decision logs from PBIs or repos | Check accuracy and freshness |
| Is info going stale? | Broken links, flagged doc bugs, missing owners, update lag | High doc-bug reports can mean healthy engagement |
| Do handoffs cut waiting? | Work item age/blocked time during absences; backup feedback | Do not credit docs alone for every change |
| Does quality hold? | Post-release defects, ops incidents, DoD compliance | Faster shipping with more bugs is not success |

### 22.2. Never Weaponize "Bus Factor" Against Individuals

**Bus factor** describes knowledge concentration risk—how few people disappearing would stall work. It is a **risk indicator**, never a personal score or excuse to pressure one specialist into perpetual availability.

Instead of "Duy is the only one who knows reservations so he must answer on vacation," ask:

> "What knowledge concentration risk sits in reservation logic? How can we co-review, write an ADR, add tests, and rehearse handoffs so others operate it safely?"

### 22.3. Pick Metrics That Drive System Fixes

If newcomers lose two days waiting on test-log permissions, fix **provisioning workflows and access guides**, rather than telling newcomers to "onboard in one day."

If a runbook goes stale, inspect **where doc updates were skipped in change workflows** and review habits—do not punish individuals for low page counts.

## 23. End-to-End Scenario: Reservation Specialist Goes on Leave

**Context:** A workshop platform team has a Product Owner, Developers, QA, and operations across sites. The Sprint Goal targets accurate seat booking and trustworthy status. Specialist **A**, deepest on transactions, will take two weeks of leave.

### 23.1. Before Improvement

- The "last seat, two concurrent requests" rule was discussed in a call with no ADR.
- Concurrency tests live on a personal branch, not yet in CI.
- An old data-repair command sits buried in chat history.
- Newcomer **B** knows the service name yet not how to run integration tests.
- Timeout runbook links to a renamed dashboard.
- Product Owner plans pulling an email feature while core booking risks remain open.

If A leaves today, the team risks stalling **or** rushing unsafe stale commands.

### 23.2. Pre-Leave Preparation

| Issue | Action to Take | Readiness Evidence |
|---|---|---|
| Tricky transaction rules | Co-author ADR with options and risks | Others accurately explain the decision |
| Missing concurrency test in main flow | Review and integrate fitting tests | Pipeline runs reproducibly |
| Unclear recovery steps | Update runbook safely | Backup rehearses diagnosis in safe env |
| Newcomer cannot run tests | Fix README/testing guide, brief pairing | B runs tests and interprets results |
| Unverified data-fix command | Never copy blindly; align on approved process | Clear escalation or vetted safe action |
| Unclear goals/priorities | Align Sprint Goal, PBIs, and risks with PO | Decision on email vs. core flow logged |
| Backup lacks permissions | Request access per policy and test beforehand | Scoped individual access verified—never share A's login |

### 23.3. Illustrative One-Week Prep Plan

| Day | Activity | Expected Value |
|---|---|---|
| 1 | Audit what only A knows; pick top risks | Avoid wasting time on trivial details |
| 2 | A and B co-review ADR, tests, data boundaries | Transfers key engineering rationale |
| 3 | B runs tests and rehearses runbook diagnosis | Exposes missing permissions or broken steps |
| 4 | Update docs from feedback; link PRs/backlog | Knowledge lands where future readers look |
| 5 | Finalize status handoff, backups, escalation | Supports leave without A online |

**This schedule is illustrative**, not a promise every dependency clears in five days. Major risks or steep learning curves require adjusting priorities and scope early.

### 23.4. While A Is Away

Suppose the registration API starts timing out. B:

1. Opens the runbook from the entry page.
2. Checks trigger alert, version, and applicability.
3. Inspects dashboards/logs under authorized permissions.
4. Cross-checks data-consistency ADR and tests.
5. Upon seeing data-loss or over-capacity signs, **triggers the incident workflow** rather than running ad-hoc data scripts.
6. Logs findings, decisions, and related updates so A catches up cleanly upon return.

**Never call A on vacation simply because others skipped reading docs**, unless covered by formal, legal on-call agreements. Design the team so people on leave truly rest.

### 23.5. Upon A's Return

Give A a short catch-up path:

- Decision log: which choices changed?
- Product Backlog: what reordered and why?
- ADRs/runbooks: what updated?
- Incident records: any incidents, impacts, and preventive actions?
- Key PRs and tests: technical changes to review next.

A brief sync handles **remaining ambiguities**, rather than reconstructing two weeks from memory.

## 24. Second Scenario: New Member in Another Time Zone

**Context:** New member B works in a different time zone with only two overlap hours with most peers. The onboarding buddy has heavy meetings. B must understand the registration API and land a small bug fix.

### 24.1. Approach That Causes Delays

1. B gets an onboarding doc with no clear start page.
2. Doc lists a different JDK than the pipeline.
3. B asks in chat and waits overnight.
4. Buddy replies with one unexplained command.
5. B repeats questions on the next item for lack of context.

### 24.2. Improved Approach

1. **Start here:** B finds repo, Product Goal, and access-request steps.
2. **Verified quickstart:** B builds/tests in supported environment.
3. **Domain guide:** B learns "request received" vs. "confirmed."
4. **ADR/tests:** B sees why transactions are guarded and how to verify.
5. **Strong async question:** B logs error, trials, and links so another time zone replies with context.
6. **Overlap pairing:** Two members resolve remaining ambiguity and land a small PR.
7. **Close the loop:** B fixes the stale quickstart section so future joiners avoid the snag.

### 24.3. Evaluating Effectiveness

Never ask "how much slower did B onboard?" Ask instead:

- Could B **find authoritative sources independently**?
- Which questions still depended on someone asleep?
- Which pages were stale or lacked access info?
- Could buddies focus on deeper skills and decisions instead of repeat questions?
- Could B ship a small verified change alongside peers?

**Growing independence** pairs with support; too little interaction leaves misunderstandings festering.

## 25. Third Scenario: Urgent Change While Decision Maker Is Away

A partner announces weekend API rate-limit changes. The Product Owner is on leave; developers must keep workshop registration from failing en masse.

### 25.1. Separate Three Decision Tiers

| Tier | Example | Handling |
|---|---|---|
| **Urgent ops within delegated bounds** | Enable pre-approved safe load shedding | Execute per runbook, log timeline, notify appropriately |
| **Technical change within team scope** | Tune timeout/retry with tests and policy | Review, test, CI, log risky choice |
| **Major product or commitment shift** | Drop a Must Have or move hard launch date | Route to authorized executive or designated delegate |

**A runbook never grants extra decision authority.** If the backup lacks authorization to alter user data or product policy, the doc must point to the right authority rather than offering a rule-breaking shortcut.

### 25.2. After the Decision

Record:

1. Evidence of the partner change.
2. Risks and options weighed.
3. Decision with named authority.
4. PRs/configs, test outcomes, and operational effects.
5. Follow-up items for the Product Owner upon return.

That lets **absent members trace the full decision chain** rather than relying on scattered stories.

## 26. "Missing Docs" vs. "Wrong Docs" Require Different Handling

Missing details make readers ask. **Wrong details written confidently** are far deadlier—especially around migrations, permissions, or recovery.

### 26.1. Classifying Doc Bugs

| Finding | Concern Level | Action |
|---|---|---|
| Missing link to tests | Can stall onboarding | Add at entry page linking authoritative source |
| Ambiguous jargon | Can cause business bugs | Add examples and specialist definitions |
| Stale build command | Blocks multiple newcomers | Fix and verify in clean environment |
| Wrong dashboard link | Slows incident triage | Update runbook; verify with backup |
| Wrong production procedure | Can cause outage or data loss | **Halt use, mark unsafe, alert authority, re-verify** |
| Old ADR lacking forward link | Risks applying retired design | Mark superseded, link new ADR and scope |
| Doc containing secrets | Security breach risk | Follow security workflow: revoke/rotate if exposed, restrict distribution |

### 26.2. Do Not Fix Stale Docs with Vague Reminders

"Everyone needs to update the wiki more often" changes nothing. Ask:

- Which change produced the drift?
- Why weren't doc updates part of reviews/DoD?
- Are there too many duplicate copies?
- Is ownership clear with edit permissions?
- Can tests or linters catch drift early?
- Who must be alerted on high-risk changes?

### 26.3. State Confidence Explicitly When Unrehearsed

If a new runbook was only reviewed on paper, mark **"not yet rehearsed in target environment"** instead of "fully verified." When products shift, readers must separate tested reality from assumptions.

## 27. Feeding Incident and Retrospective Learnings into Knowledge

Incidents expose system limits, yet the learning loop breaks if conclusions remain in a postmortem meeting without updating docs, tests, or habits.

### 27.1. From Incident to Verifiable Action

Example after registration timeouts:

1. **Detect:** alerts and Support log errors.
2. **Respond:** mitigate impact, protect data and users.
3. **Investigate:** pinpoint slow dependency; note retry step risked duplicates.
4. **Decide:** adjust retry/idempotency per verified design.
5. **Update knowledge:** ADR/risks, runbook, testing guide, alerts.
6. **Add tests:** verify timeout and retry paths.
7. **Rehearse:** backup practices diagnosis and states escalation rules.
8. **Review:** did recurrence drop, and how did detection speed and impact shift?

### 27.2. Sprint Retrospective Adapts Knowledge Habits

The Scrum Team can ask:

- Which missing knowledge regularly blocked PBIs?
- Which decisions repeated because records weren't found?
- Did newcomers or returning members hit identical snags?
- Which doc type should we **stop maintaining** due to low value?
- What small tweak keeps doc updates moving alongside code/tests?

Never wait for Retrospective to fix a dangerous runbook. Safety and user-impacting doc errors require **immediate correction**.

## 28. Balancing Completeness with Maintainability

Knowledge has value when **readers finish tasks safely**. Bloated wikis overwhelm newcomers; bare-bones ones hide traps.

### 28.1. Layered Information

A helpful structure:

1. **1–2 minute landing page:** goals, users, entry points, key links.
2. **Task quickstarts:** immediate actionable steps with prerequisites.
3. **Contextual explanations:** ADRs, domain guides, architecture maps.
4. **Deep reference:** tests, contracts, alerts, data internals, postmortems.
5. **History:** superseded choices and retired docs with clear warnings.

Readers stop at the depth they need without wading through the whole library.

### 28.2. Do Not Automate Pure Formality

Schema-generated pages nail field names yet miss **business meaning**. Auto-generated code graphs capture every wire yet never explain **why services split that way**.

Blend:

- **Generated reference** for what machines extract reliably.
- **Human explanation** for intent, trade-offs, and context.
- **Tests/examples** for verifiable behavior.
- **Version links** so release docs stay accurate.

### 28.3. "Just in Time" Beats "Document Every Hypothetical"

Do not demand specs for hundreds of imaginary edge cases nobody needs yet. Still, for **known critical risks like data loss, authorization, and recovery**, ensure sufficient detail before real incidents hit.

## 29. Common Mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| "Agile needs no documentation" | Knowledge trapped in veterans' heads | Keep just-enough docs for collaboration and ops |
| "More wiki pages means better" | Bloated, unsearchable, stale | Measure task-completion ability |
| "Saving whole chat logs is enough" | No clear conclusions or source of truth | Summarize decisions, rationale, and links |
| "Having a link means newcomers understand" | Dead links, access gaps, missing context | Test readability with actual newcomers |
| "Docs replace all human interaction" | Newcomers isolated; misconceptions linger | Pair, review, and mentor as needed |
| "Pinging someone on leave is fastest" | Reinforces dependency; disrespects rest | Use handoffs, backups, and runbooks |
| "If ADR author leaves, nobody may touch it" | Ownership stalls on one person | Group ownership and superseding rules |
| "Having a runbook means no drills needed" | Broken commands/access stay hidden | Rehearse in safe environments |
| "Following a runbook grants full authority" | Exceeds permissions; risks data | State preconditions, access limits, escalation |
| "Secrets are fine in internal wikis" | Exposed via sharing and edit history | Secret managers and least privilege |
| "Source of truth means copy into every tool" | Diverging copies | One authoritative home; link elsewhere |
| "Longer meeting notes are better" | Decisions buried in raw transcripts | Highlight conclusions, owners, next steps, limits |
| "No async reply means yes" | Sleeping/absent teammates lose voice | Explicit response rules and authority |
| "Docs-as-code means all docs in public Git" | Leaks sensitive info | Store content matching access needs |
| "Green link checker proves docs are right" | Business or env steps still wrong | Human review and hands-on testing |
| "Every PBI needs a new ADR" | Bureaucracy and duplication | Trigger ADRs by decision impact |
| "Save doc updates for next Sprint" | Backups and absentees hit stale guides | Keep essential updates attached to changes |
| "Low bus factor means that person works on vacation" | Worsens single-point dependency | Share knowledge and train backups |
| "One walkthrough means newcomer handles all" | Hides onboarding gaps | Buddies, hands-on practice, feedback |
| "Judge Developers by wiki pages written" | Floods repo with useless prose | Measure team-level usefulness |
| "Put every production fix command raw in runbooks" | Hazardous without preconditions | Add guards, checks, permissions, approvals |
| "Newcomer confusion means weak newcomer" | Leaves bad docs broken | Test information usability |
| "Deleting old docs removes clutter" | Loses history behind legacy behavior | Mark deprecated/superseded and link |
| "More meetings mean shared knowledge" | Absentees still miss outcomes | Write crisp decisions, rationale, next steps |

## 30. Exercise 1 — Spot Dangerous Knowledge Dependencies

**Scenario:** A six-person team maintains the registration service. A knows all transactions and data; B knows CI; C maintains UI docs; D knows business rules; E runs on-call ops; F just joined.

Observations:

- Only A knows how to repair data after duplicate writes.
- E's runbook points to an old dashboard.
- CI upgraded JDK, yet B's README still lags.
- D explained workshop cancellation in a call with no written acceptance examples.
- F asked three people just to run integration tests.
- C wrote clear docs that are not linked from onboarding.

### Questions

1. Which risks could **harm users**, and which mainly **slow onboarding**?
2. Pick the **top three priorities** and justify the order.
3. For data recovery, what combination of ADR, runbook, or practice is needed? Why?
4. Should A's production fix commands be pasted straight into the shared README?
5. How many repeat questions would fixing the "Start here" page eliminate?
6. How do you verify fixed docs **actually work**, not just add pages?
7. Who should own these docs when original authors are away?
8. What pattern tests reduced dependency without ranking individuals?

### Suggested Solution Guide

**Prioritize data-loss and recovery risks first**, given high impact and extreme concentration. A should partner with a backup to build an authorized, safe-env-tested runbook, plus an ADR capturing transaction design rationale if missing. Next, fix the dashboard runbook, update toolchain and integration-test instructions in authoritative homes, and link C's docs from Start Here. The domain guide needs concrete cancellation examples so F and peers align on business rules.

**Never paste unguarded production repair commands** into open READMEs. Verify fixes by having **someone unfamiliar walk through from the entry point**, logging snags and closing gaps.

## 31. Exercise 2 — Write a Leave Handoff

**Prompt:** You are taking two weeks of leave. PBI "Last-seat registration" is coded yet fails DoD because concurrency integration tests have not run in the target env. A partner may alter an API next Wednesday. Your backup can review backend code yet lacks permission for one ops dashboard.

### Requirements

Write a handoff covering:

1. Related Sprint/Product Goal.
2. **Honest status** of the PBI without falsely calling it Done.
3. Links to PR, tests, ADR, or key docs.
4. Partner-change risk and date.
5. Missing permission and proper request workflow.
6. Backup person/group and decision-authority bounds.
7. Signals triggering the incident process.
8. Verification steps upon your return.
9. Safeguards ensuring routine issues do not contact you on leave.

### Approach Hint

Do not dump two weeks of narrative; supply **latest state, links to authoritative truth, backups, and open decisions**. Because dashboard access is not yet granted, **never hand off assuming the backup already has access**.

## 32. Exercise 3 — ADR, Runbook, or FAQ?

Pick the best doc type for each scenario and explain why.

| Situation | Usually Best Fit | Rationale |
|---|---|---|
| Why DB transactions prevent over-capacity confirmations | **ADR** | Needs architecture rationale, options, consequences |
| Abnormal timeout alert needing safe on-call diagnosis | **Runbook** | Needs steps, permissions, abort rules, escalation |
| Newcomer cannot run integration tests | **Testing guide / Quickstart** | Needs repeatable setup and verification steps |
| Users confuse "request submitted" with "confirmed" | **Domain guide / FAQ + examples** | Needs business definitions and examples |
| Product Owner reorders features based on user feedback | **Product Backlog + decision note** | Needs active decision and traceability |
| An old ADR is no longer valid | **New ADR/supersedes + history link** | Preserves existing context |
| Vendor alters API with multiple consumers | **Contract/update note + targeted notice** | Affected parties learn changes and required actions |

**One situation may use supporting docs**, yet avoid copying long identical text across seven places where each diverges.

## 33. Exercise 4 — Design an Experiment to Cut Waiting on Others

**Context:** A distributed team sees repeat weekly questions asking "How do I run integration tests?" and backup on-call responders wait a day for dashboard links. No reliable baseline exists on time spent hunting answers.

### Requirements

1. Write a testable **improvement hypothesis** for two Sprints.
2. Pick **two small doc updates** with direct leverage.
3. Define one newcomer trial and one backup trial.
4. Pick metrics covering **wait time, repeat questions, and guide accuracy**.
5. State guardrails for **permissions, security, and quality**.
6. How do you avoid bias from testing only with repo veterans?
7. If lookup time drops yet production bugs rise, what do you conclude?
8. How will you decide whether to keep, revise, or drop the practice?

### Suggested Solution Guide

**Hypothesis:** With a clear entry point, tested quickstart, and permission-verified runbook for backups, **information-blocked wait time will decrease** without raising operational errors.

**Trials:** Have someone unfamiliar complete a task from the guide; have a backup rehearse diagnosis in a safe environment. Log friction points, repeat questions, and link/permission gaps—never turn trial speed into an individual KPI.

**Guardrails:** Never expose secrets, over-provision access, skip tests, or run unapproved production edits. If bugs rise, inspect **accuracy, risk coverage, and practical usability of knowledge**, not page-read counts.

## 34. Team Knowledge-Base Self-Assessment Checklist

This is a **learning and improvement template**, not a mandatory Scrum, Kanban, or XP artifact.

~~~text
ENTRY POINT / SEARCH
[ ] Is there a "Start here" pointing to each info type?
[ ] Can newcomers find repos, Product Goal, tests, and support channels?
[ ] Do summaries link back to authoritative primary sources?
[ ] Do retired ADRs/runbooks/docs show clear deprecation warnings?

ESSENTIAL CONTENT
[ ] Does the quickstart work end-to-end in supported environments?
[ ] Does the domain guide include key glossary terms and examples?
[ ] Do ADRs explain why and when to revisit decisions?
[ ] Do runbooks list preconditions, access, safe steps, success, escalation?
[ ] Does the testing guide point to high-risk suites?
[ ] Are Product Backlog and priority changes traceable?

ABSENCE / ASYNC
[ ] Do open work items show honest statuses?
[ ] Do handoffs include risks, blockers, links, and backups?
[ ] Can routine work proceed without bothering people on leave?
[ ] Does the working agreement clarify overlap, urgency, reply channels?
[ ] Are incidents handled via incident processes, never casual chat?

SECURITY / PERMISSIONS
[ ] Zero passwords, tokens, or PII copied into docs?
[ ] Are access-request steps documented instead of shared logins?
[ ] Are sensitive docs properly access-controlled?
[ ] Have backups verified access ahead of needing it?
[ ] No unguarded production-altering commands missing preconditions/approvals?

MAINTENANCE / VERIFICATION
[ ] Clear steward group/role and backup?
[ ] Update triggers linked to API, build, and operational changes?
[ ] Easy feedback path for stale docs or broken links?
[ ] Tested hands-on by newcomers and backups?
[ ] Affected teams notified when major decisions shift?
[ ] Impact inspected alongside flow, DoD, incidents, and quality?
~~~

Do not use this checklist to push Developers to write more pages. Pick **one or two gaps clearly blocking people** and test fixing them next cycle.

## 35. Self-Check Questions

1. Why do distributed teams lose context faster when key knowledge holders are away?
2. How does tacit knowledge differ from explicit written knowledge?
3. Why is a runbook never rehearsed by a backup still risky?
4. What harm can a findable yet wrong-version document cause?
5. What minimal docs help onboard onto a new repo?
6. Does "single source of truth" require putting everything into one tool?
7. How do ADRs, runbooks, and decision logs differ?
8. When an ADR stops holding true, why preserve history and link forward?
9. In a leave handoff, which statuses and risks must be explicit?
10. If someone disappears unexpectedly without handing off, what pre-existing structure does the team rely on?
11. Why can "no reply in two hours equals yes" be unfair or unsafe?
12. When should teams switch from async waiting to live sync or incident channels?
13. What must never be put into READMEs or broadly shared wikis?
14. How do you ensure backups hold proper access without sharing personal credentials?
15. Which docs should update when workshop last-seat transaction logic changes?
16. Why can essential knowledge updates count as part of finishing a PBI?
17. Does Scrum require a new ADR or wiki page for every PBI?
18. How do you verify doc accuracy beyond running a link checker?
19. Why are wiki page counts or edit counts poor individual KPIs?
20. Name two signals showing newcomers can self-serve more effectively.
21. If a doc contains wrong data-repair steps, what is the safe action sequence?
22. When Support spots outdated instructions confusing users, where should that feedback go?
23. If an incident is discussed in Retrospective without changing tests or runbooks, is learning complete?
24. How do you combine docs with pairing, reviews, and mentoring to prevent both single-person bottlenecks and newcomer isolation?

## 36. Key Takeaways and Application

**Retaining knowledge for newcomers and absent teammates** is not about "writing lots of docs." It is a distributed Agile team's capability to **keep coordinating, making sound decisions, and operating safely when original context holders are away**.

Core principles:

1. **Start from blocking or harm risks:** prioritize knowledge tied to quality, data, decisions, and operations.
2. **Help readers reach the right source:** clear entry points, clean links, no conflicting "official" copies.
3. **Keep both rationale and action:** ADRs for trade-offs, runbooks for execution, domain guides for rules, handoffs for status.
4. **Verify docs through use:** newcomers and backups must test them safely with support available.
5. **Tie updates to real changes:** review code, tests, business rules, and essential docs together as PBIs evolve.
6. **Keep ownership, versions, and escalation clear:** people on leave rest; backups hold real authority and access.
7. **Protect data and permissions:** clear docs never justify exposing secrets or bypassing production controls.
8. **Measure usefulness, not page volume:** track wait times, safe task completion, quality, and reader experience.
9. **Keep human interaction alive:** pairing, reviews, and technical dialogue remain vital for passing tacit knowledge.
10. **Close the learning loop:** feedback from newcomers, incidents, and retrospectives must drive updates and re-verification.

Before ending a workday or Sprint, ask: **"If the person who knows this work best is absent tomorrow, can teammates locate true state, decision rationale, safe verification steps, and authorized contacts to keep going?"** If not, you have found a concrete improvement opportunity to **cut waiting, uphold quality, deliver Increments incrementally, and adapt through early feedback**.
