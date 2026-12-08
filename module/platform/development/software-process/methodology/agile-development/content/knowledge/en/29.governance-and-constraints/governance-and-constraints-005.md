# Collaborating with Customers When Contracts or Procurement Are Rigid

## 1. Opening Scenario: The Customer Wants Changes, Yet the Contract Is Locked

A training organization hires a vendor to build an online learning platform under a tender with **fixed budget, fixed deadline, and a fixed deliverable list**. The contract specifies course registration, lesson playback, progress reports, account administration, and acceptance testing. After two Sprints, the customer tries a working build and notices:

- New learners do not understand what the message "registration processed" means.
- Some learners register yet cannot find the button to open the first lesson.
- Operations wants to fix this experience before building summary reports.
- The vendor fears reordering or adjusting content will look like **failing to deliver the tender specification**.
- Business users on the client side give daily feedback, yet **hold no authority to amend the contract**.

Both extreme reactions cause harm:

> "Agile means adapting, so just follow user requests and sort paperwork out later."

and

> "The contract is signed so we can't discuss solution changes; wait until final acceptance."

The first reaction risks **breaching obligations, payment disputes, invalid approvals, or missing audit trails**. The second delivers the full checklist while **failing to solve real usage problems**, surfacing mismatches far too late to fix.

In the **Governance and Constraints** chapter of **AGILE_DEVELOPMENT**, this lesson examines how to sustain **customer collaboration, early feedback, incremental delivery, and continuous improvement** while respecting contracts, tender terms, budgets, mandatory standards, and decision authorities. User stories, Product Backlogs, Scrum, Kanban, XP, and flow metrics help clarify value **within permitted bounds**, never as excuses to drop obligations.

**Guiding principle:** *Learn early to make better decisions; execute every change within defined responsibilities and authority.*

## 2. What Does "Customer Collaboration Over Contract Negotiation" Truly Mean?

The Agile Manifesto states one of four core values:

> **Customer collaboration over contract negotiation.**

This value **never says contracts are useless**. It means once a contract or agreement exists, parties still talk, clarify problems together, inspect working software, and refine shared understanding—never using an upfront document as a substitute for collaboration.

To read it accurately, recall the Manifesto's phrasing: **while there is value in the items on the right, we value the items on the left more**. Therefore:

1. **Contracts establish boundaries and accountability**, especially in public procurement, large enterprises, or regulated products.
2. **Collaboration surfaces real needs** and prevents costly divergence before it is too late.
3. **Changes must be classified and approved by proper authority**, never equating business feedback with power to rewrite signed obligations.
4. **Product value is the aim**, yet never achieved by hiding breaches, cutting quality, or raising cost unilaterally.

For example, a customer noting "the confirmation button is confusing" is **vital product information**. The team investigates behavior, checks existing criteria, and proposes fixes within bounds. Yet requesting "a brand-new certification system outside signed scope" may require formal change procedures beforehand, regardless of user enthusiasm.

### 2.1. Distinguish Three Interaction Layers

| Layer | Question | Example |
| --- | --- | --- |
| **Product learning** | What do users need, and what isn't working? | Learners misread the registration status |
| **Technical execution** | Which designs and plans can change within scope? | Clarify status UI, add tests per standards |
| **Obligation governance** | Does an adjustment alter cost, timeline, scope, acceptance criteria, or data rights? | Propose swapping one contract item for another |

These three layers connect yet **do not share the same decision workflow**. Product findings must convert into permitted technical adjustments or formally approved change proposals at the right governance tier.

### 2.2. Agile Is Not an Exemption from Accountability

Never claim:

- "The Product Owner agreed verbally, so the contract changed automatically."
- "Everyone clapped at Sprint Review, so legal acceptance is done."
- "Release first to prove we're Agile; verify data permissions later."
- "Story points increased, so the vendor gets paid extra automatically."

Approval authority, price changes, timelines, payments, acceptance, and dispute handling **depend on actual contract terms and applicable rules**, never Agile vocabulary.

## 3. Understanding Procurement Mechanisms and Binding Document Chains

Effective collaboration starts with knowing **which documents create obligations and who may amend them**. Contracts often involve a stack of documents:

| Document or Mechanism | Typical Purpose | Questions to Clarify |
| --- | --- | --- |
| **RFP / tender specifications** | Describes needs and vendor selection rules | What is mandatory vs. desired? |
| **Vendor proposal / bid** | Describes proposed solution, scope, commitments | Which sections were incorporated as binding? |
| **Master Agreement / main contract** | Legal relationship and general terms | Order of precedence, change rules, liability? |
| **Statement of Work (SOW) / annex** | Scope, deliverables, milestones, duties | At what granularity are mandatory outputs specified? |
| **Acceptance criteria / acceptance plan** | Evidence needed to accept outputs | Who signs, at which milestones, how defects are handled? |
| **Payment terms / milestones** | Links delivery, paperwork, and payout | Does Sprint demo tie to payment or not? |
| **SLA / service commitments** | Service levels and breach remedies | Applies post-launch or earlier? |
| **Security, data, accessibility terms** | Risk controls and domain obligations | Which standard applies; who verifies? |
| **Change control procedure** | Proposing, assessing, and approving changes | Which changes need written sign-off; who signs? |
| **Internal procurement / audit policy** | Spend control and traceability | What records, approvals, and retention apply? |

**Not every engagement has all these documents**, and legal precedence varies across organizations. Ask authorized owners **which documents actually bind the project**, rather than guessing.

### 3.1. Constraints Go Beyond "Signed Scope"

A contract may fix:

- **Budget or contract price.**
- **Deadlines and delivery milestones.**
- **Feature lists or deliverables.**
- **Quality standards and acceptance criteria.**
- **Technology stacks, data residency, or integration constraints.**
- **Security, approval, record-keeping, and audit steps.**
- **Staffing qualifications, access rights, or subcontractor rules.**

There is no universal rule saying "if time and price are fixed, scope is freely swappable." When **scope is also binding**, teams cannot unilaterally drop an item just because another feels more valuable.

### 3.2. Know Where Boundary Interpretation Authority Sits

Developers and Product Owners spot ambiguities, yet **should never issue legal conclusions** like "that clause probably doesn't apply" or "the client used the demo, so acceptance is implied."

When contract terms are ambiguous or high-impact, work with **contract managers, procurement, legal counsel, and delegated authorities**. This lesson teaches Agile collaboration—**not legal contract interpretation**.

## 4. Mapping Stakeholders and Decision Authority Before Accepting Changes

A common source of disputes is that **people giving product feedback are not the people authorized to amend contracts**.

### 4.1. Common Roles

| Role | What They Typically Know or Own | What Never to Assume |
| --- | --- | --- |
| **End users** | Real UX friction and unmet needs | Authority to alter contract duties |
| **Customer business reps** | Operational workflows, priorities, usability needs | Authority to approve extra budget |
| **Product Owner** | Maximizing product value and managing Product Backlog in Scrum | Automatic authority to rewrite SOW or legal commitments |
| **Developers / delivery team** | Design, risk estimation, building Increments meeting DoD | Authority to relax contractual acceptance bars |
| **Scrum Master** | Supporting Scrum adoption, transparency, effectiveness | Default signer for acceptance or legal issues |
| **Procurement / buyer** | Purchasing rules, records, approval governance | Detailed grasp of every UX interaction |
| **Contract manager / legal** | Obligations, change procedures, legal bounds | Ownership of daily product value calls |
| **Sponsor / budget owner** | Investment objectives and financial authority | Authority to waive specialist safety controls |
| **Security, privacy, operations** | Safety, data, infrastructure, release conditions | Treating every suggestion as a "scope change" to block |
| **Vendor / delivery lead** | Delivery capacity, cost, dependencies, sell-side obligations | Authority to decide on behalf of buyer's signers |

One person may hold multiple hats, yet **Agile roles and legal signing authority remain distinct**.

### 4.2. Authority Matrix for a Proposed Change

| Decision Type | Who Prepares the Facts? | Who Must Approve Under Real Authority? |
| --- | --- | --- |
| Clarify acceptance examples inside signed scope | PO/business rep + Developers | Authorized content clarifier; check if acceptance criteria shift |
| Reorder PBIs in execution plan | PO and team, checking dependencies | PO's Product Backlog authority, without breaking binding milestones/outputs |
| Choose code structure or library within standards | Developers + relevant specialists | Technical ownership and architecture approval if applicable |
| Drop or add a signed deliverable | PO, buyer, vendor impact assessment | Contract-change authority and procurement process |
| Shift dates, price, or payment milestones | Contract manager, PM/procurement, vendor | Budget/contract approval authority per policy |
| Alter security or data-processing rules | Security/privacy, legal, engineering | Authorized role under policy and applicable law |
| Sign acceptance / release payment | Team supplies evidence | Designated acceptance signer per contract |

This is a **thinking template**, not a binding authority chart. In practice, specify **exact titles, delegates, basis, and approval channels**.

### 4.3. Why a Meeting with the PO May Not Be Enough

A Product Owner may own value maximization yet **lack authority to add spend or alter procurement scope**. Enable regular PO collaboration while routing out-of-bounds decisions to buyers/sponsors promptly.

**Never use "the PO agreed" to bypass mandatory approvals.** Conversely, never force the PO through a committee for adjustments squarely within delegated bounds.

## 5. Classifying Feedback: Clarification, In-Scope Adjustment, or Contract Change?

To keep feedback from turning into conflict, classify it before building.

| Feedback Type | Signals | Appropriate Action |
| --- | --- | --- |
| **Defect vs. existing obligation** | Behavior violates signed/agreed criteria | Fix to meet obligations and DoD per responsibilities |
| **Clarifying ambiguity** | Parties interpret terms/conditions differently | Capture examples; confirm interpretation with authorized role |
| **In-scope design improvement** | Changes presentation without breaking function/standards/constraints | PO and Developers evaluate; log decision cleanly |
| **Reordering execution** | Defer a PBI briefly while still meeting final duties | Update plan and communicate milestones/dependencies |
| **Swapping a committed deliverable** | Drop Report A to build Dashboard B | Run contract change assessment if terms disallow swaps |
| **Adding new capability** | New certificates or integrations absent from scope | Propose, analyze impact, seek prior approval |
| **Changing dates, price, or acceptance** | Shift deadlines, sign-off criteria, or payment triggers | Formal change control and contract authority |
| **Mandatory safety fix** | Data-access flaw or missing mandatory control found | Protect users, implement required control; assess contract impact if needed |

**Labels do not alter legal reality.** Calling a scope-doubling feature "backlog refinement" does not put it inside the contract. Conversely, fixing a defect against signed criteria is not automatically a billable change request.

### 5.1. Seven Quick Triage Questions

1. Does the new behavior **alter committed deliverables**?
2. Does it raise or lower quality, security, or data-rights requirements?
3. Does it shift **milestones, price, payment terms, or liabilities**?
4. Does it touch formal acceptance criteria or referenced specifications?
5. Can **execution order or design** adapt while meeting every obligation?
6. Does the person giving feedback hold authority to **clarify, prioritize, or amend the contract**?
7. What thresholds, procedures, or signers does the contract define for changes?

When unsure, mark **"pending scope/authority confirmation"** rather than guessing.

### 5.2. Never Let Scope Debates Halt Learning

Teams can still **listen, analyze, and run non-invasive prototypes** to understand needs, provided resources and permissions allow. Yet **production build, release, or new commitments** await proper approval and paperwork.

## 6. Keep the Product Goal as a Compass, Not a License to Rewrite Contracts

A Product Goal might state:

> "New learners can self-register for free courses and begin studying reliably."

This guides PBI ordering and valuable slicing. Meanwhile, the contract may also specify **admin features, reports, integrations, and separate acceptance criteria**.

**The Product Goal steers product decisions; it does not cancel signed mandatory deliverables.**

### 6.1. Outcome vs. Deliverable

| Outcome Goal | Supporting Deliverable or Capability | Evidence |
| --- | --- | --- |
| Learners know registration succeeded | Clear confirmation state, consistent API | Usability tests + acceptance/integration tests |
| Learners open first lesson unhindered | Valid course access, clear link to first lesson | Real journey test, authorization tests |
| Admins report progress accurately | Reporting UI, accurate progress data | Acceptance tests + data reconciliation |
| Learner data stays protected | Authentication, authorization, clean logging | Applicable security tests and reviews |

Deliverables often enable outcomes; signed contract deliverables cannot be dropped casually just because an early outcome improved.

### 6.2. Example Priority Update Within Scope

> "Learner testing showed registration confirmation is unclear, keeping first-lesson drop-off risk high. Within signed registration scope, we propose clarifying success/error states and verifying this flow next Sprint. Admin reporting stays in our mandatory list; we'll check final milestones and only propose written changes if dates or deliverables cannot hold."

This message honors both **value learning** and **commitment accountability**.

## 7. User Stories and Backlogs Spark Dialogue Inside Boundaries

User stories work because they invite **conversation and acceptance examples**, not because they override an SOW.

### 7.1. From Contract Clause to User Story

Suppose the contract states: "The system shall allow learners to enroll in free courses and view enrollment status."

A user story:

> "As a signed-in learner, I want to enroll in a free course and get accurate confirmation so I can start learning without guessing status."

In refinement, PO, Developers, and domain reps ask:

- If two requests arrive concurrently, can two active enrollments be created?
- If the client times out after the server commits, what should responses and status checks show?
- If an account lacks access, is other learners' data protected?
- Where should the link to the first lesson appear?

These questions either **clarify existing obligations** or **surface a new change candidate**. Before classifying, avoid labeling every example "scope creep" or "automatically included."

### 7.2. Vertical Slices for Early Feedback

Instead of delivering "all UI," then "all backend," then "all database," slice usable behaviors:

1. Valid account enrolls in a free course, saves accurately, displays status.
2. View enrolled courses per access rules.
3. Open first lesson based on enrollment status.
4. Additional reports or notifications per approved scope and order.

Every piece **called Done** must meet DoD. Slices enable early inspection and integration; **they do not automatically split contractual acceptance or payment terms**.

### 7.3. Product Backlog Adapts While Contract Baseline Stays Protected

In Scrum, the Product Backlog is an emergent, ordered list of improvements. Legal agreements may still require **tracking a scope baseline** and proving deliverables.

One tracking approach:

| Obligation ID | Related PBIs | Verifiable Behavior | Status | Notes |
| --- | --- | --- | --- | --- |
| C-REG-01 | STORY-12, STORY-14 | Valid registration, accurate status | In progress | Timeout test pending |
| C-LEARN-02 | STORY-17 | Open first lesson with access rights | Not started | Depends on API contract |
| C-REPORT-03 | STORY-22, STORY-26 | Progress reports per contract rules | Refined | Later acceptance milestone |

IDs here are **illustrative**, not a Scrum standard. Never turn every PBI into a legal clause; just keep **obligations traceable while ordering the backlog by value**.

## 8. Where Adaptation Is Possible Without Amending Clauses (If Permitted)

Contracts may fix several dimensions while leaving the team room to adapt.

| Potential Flex Area | Example | Boundary to Check |
| --- | --- | --- |
| **Execution order** | Build registration before reporting | Binding milestones and dependencies |
| **UI copy / design** | Reword confirmation for learner clarity | Accessibility, brand, approved design rules |
| **Technical implementation** | Use contract tests and CI for early integration | Tech stack, security, architecture rules |
| **Backlog granularity** | Split a large item into vertical slices | Traceability back to signed deliverables |
| **Demo / feedback cadence** | Inspect Increments every Sprint | Security, access, acceptance schedule rules |
| **Technical quality** | Add risk-based tests, verified refactoring | DoD, budget, relevant procedures |
| **User discovery** | User interviews, viewing prototypes | Data rights, research approvals if required |

**Every example must be checked against actual contract language.** A contract prescribing exact tech stacks, UI templates, or sign-off chains may constrain areas flexible elsewhere.

### 8.1. Do Not Equate "Small Code Change" with "No Paperwork Needed"

A three-line change can alter business meaning or safety, while a huge refactor leaves deliverables untouched. **Classify by obligation impact**, not story points, line counts, or "feels simple."

### 8.2. Keep Discovery Separate from Release

Showing a prototype to a client enables fast learning, yet state explicitly **it is a prototype, not a Done Increment or accepted deliverable** unless conditions hold.

## 9. When Time, Price, and Scope Are All Fixed

Some engagements are bought as "fixed price, fixed date, fixed deliverable list." Agile **cannot turn an unfeasible triangle into a feasible one through buzzwords**.

When capacity and discoveries put the plan at risk, bring **evidence and options** to authorized owners instead of silently:

- Skipping mandatory tests.
- Marking non-DoD PBIs as Done.
- Shipping less without notice.
- Spending staff or budget outside approval.
- Weakening acceptance criteria after failing them.

### 9.1. Three Option Groups to Distinguish

**Group A — Improve delivery inside baseline:** Split PBIs smaller, cut WIP, integrate often, tackle dependency risks first, strengthen CI, clarify early. Preserve obligations where feasible within rules.

**Group B — Approved plan adjustments within scope:** Reorder items, adjust intermediate checkpoints, allocate permitted capacity, or agree on alternative evidence if contract and authority permit.

**Group C — Formal obligation change proposals:** When full constraints cannot hold together, prepare a contractual change request on scope, time, price, or acceptance. **Effective only after formal approval.**

There is no default rule saying "cut scope to hold the date." If scope is binding without unilateral cut rights, resolve it **through contract governance**, not quiet backlog edits.

### 9.2. Forecast Conditionally, Not with Fake Certainty

With 18 PBIs left and recent throughput averaging 4–5 items/week, division is **a rough heuristic**, never proof of hitting the date because items vary in size, dependencies, acceptance, and risk.

With representative data, use **throughput/cycle-time distributions** across scenarios. With small samples or shifting conditions, present **assumptions, uncertainty ranges, and blockers** instead of fabricating confidence percentages.

### 9.3. Transparent Renegotiation Does Not Contradict Agile

Formal renegotiation when constraints prove unfeasible can **protect the partnership**. Agile values warn against letting contracts replace all collaboration—**they never forbid formal renegotiation when warranted**.

## 10. Change Control: Turning Feedback into Clear, Decidable Proposals

When feedback touches contract duties, teams need a **clear change pathway**. A strong change request gives decision-makers value, cost, risk, and options—not merely "can we change this?"

~~~mermaid
flowchart TD
    A["Receive feedback or new finding"] --> B["Log behavior, impact, and evidence"]
    B --> C{"Likely to alter contract obligations?"}
    C -->|"Unclear"| D["Consult contract/procurement/legal authority"]
    D --> C
    C -->|"No; within current authority"| E["PO/Developers handle via backlog and verify"]
    C -->|"Yes"| F["Draft change proposal and options"]
    F --> G["Analyze scope, price, dates, quality, risk"]
    G --> H["Submit to authorized approver"]
    H --> I{"Process outcome?"}
    I -->|"Approved"| J["Update baseline/docs, backlog, and plan"]
    I -->|"Rejected"| K["Keep current obligation; choose valid path"]
    I -->|"Needs clarification"| F
    E --> L["Verify DoD, acceptance, and feedback"]
    J --> L
    K --> L
~~~

This diagram is an **illustrative workflow**, not prescribing document forms, turnaround times, or legal effect anywhere.

### 10.1. What Belongs in a Change Request?

| Field | Useful Content |
| --- | --- |
| **ID and date** | Change reference and history |
| **Request source** | Who raised it and what evidence/feedback sparked it |
| **User problem** | Current behavior and operational impact |
| **Impacted baseline** | Clauses, deliverables, or criteria affected |
| **Proposed change** | Exact additions, edits, swaps, or removals |
| **Options** | Keep as-is, change implementation, or amend scope |
| **Impact analysis** | Price, schedule, dependencies, tests, ops, security, quality |
| **Assumptions and risks** | Unknowns and validity conditions |
| **Approver** | Authority per contract/policy |
| **Decision and effective date** | Approved, rejected, or clarification needed |
| **Follow-on updates** | Baseline, backlog, plans, contract, tests, acceptance |

Avoid turning change control into **heavy paperwork for every typo**. Calibrate thresholds to real authority and contracts. Yet for major obligation shifts, skipping formality breeds disputes.

### 10.2. Never Build Out-of-Scope Work First and Ask for Sign-Off Later

If a vendor builds a new feature from verbal requests hoping for later payment, both sides face risk: the buyer may lack spending authority, and the vendor lacks payment grounds.

**Safe rule:** Before committing extra cost/scope or shipping contract-impacting changes, confirm and follow formal approval. Emergencies follow **authorized emergency procedures**, never ad-hoc exceptions.

## 11. Using Early Feedback Without Turning Sprint Review into Contract Sign-Off

**Sprint Review** in Scrum is where the Scrum Team and stakeholders **inspect Sprint outcomes and discuss adaptations**. It is not merely a demo; its goal is collaboration and adapting the Product Backlog.

**Contractual acceptance** may require formal records, test protocols, designated signers, minutes, or separate procedures. **Never equate Sprint Review with legal acceptance**, even when both share some evidence.

### 11.1. Two Parallel Feedback Loops

~~~mermaid
flowchart LR
    A["Needs and Product Backlog"] --> B["Sprint / Done slice"]
    B --> C["User and stakeholder review"]
    C --> D["Learn, clarify, prioritize"]
    D --> A
    B --> E["Evidence against contract baseline"]
    E --> F["Check acceptance criteria"]
    F --> G["Authorized signer decision"]
    G --> H["Archive records / adjust per process"]
    H -.-> A
~~~

The left loop **learns about value**; the right loop **verifies obligations and formal sign-off**. They share evidence to avoid duplicate work without merging into one step.

### 11.2. Running Productive Reviews Under Rigid Constraints

Before Review:

- Clarify learning goals, participants, and access rights.
- Mark clearly which Increments **meet DoD** vs. prototypes or unfinished work.
- Prepare domain examples, failure cases, and safe test data.
- Reference relevant contract items/criteria where helpful.

During Review:

- Let customers walk real journeys: register, confirm, open lesson.
- Capture observations and questions without turning every comment into a commitment.
- Classify **defects, clarifications, in-scope improvements, and changes needing approval**.
- Discuss value and next steps with the Product Owner.

After Review:

- Log decisions and verification follow-ups.
- Link PBIs or submit change requests as appropriate.
- Never log "accepted" unless actual acceptance steps ran.

### 11.3. Continuous Demos Cut End-of-Phase Acceptance Risk

Even if the contract sets formal acceptance at phase end, regular demos and interim checks catch **misunderstood business rules early**. Agree upfront on **the legal meaning of interim comments, previews, and trial scope** so neither side treats them as billing triggers prematurely.

## 12. Distinguishing Acceptance Criteria, Definition of Done, and Contractual Acceptance

Three inspection layers can overlap yet **never replace each other**.

| Layer | Question | Practical Role |
| --- | --- | --- |
| **PBI acceptance criteria** | Does this item's behavior match clarified expectations? | Drives dialogue and business testing |
| **Definition of Done (DoD)** | Does the Increment meet product-wide quality standards? | Formal Scrum commitment for Increment |
| **Contractual acceptance** | Does the output meet contract terms, criteria, and sign-off rules? | Basis for obligation fulfillment per applicable documents |

**Release readiness** is distinct too: a Done Increment may await operational checks, approvals, or release windows before reaching users.

### 12.1. Four Common Confusions

| Situation | What You Can Say | What Never to Claim |
| --- | --- | --- |
| Story passes some acceptance tests, misses DoD | Partial behavior verified | Increment Done |
| Increment meets DoD, awaiting contract acceptance | Scrum-compliant Done product increment | Contractually accepted |
| Acceptance signed, yet real quality flaws remain | Accepted per record; check warranty/remediation duties | Software has zero defects |
| Increment Done and approved for release, not yet live | Ready under verified conditions | Users received value or outcomes improved |

### 12.2. Never Lower DoD to Hit Milestones

In Scrum, **quality does not decrease** during a Sprint. Work failing DoD is not part of a Done Increment. If a contract sets higher security or quality bars than current DoD, teams must meet **applicable requirements**, never citing a weaker DoD as an excuse.

Likewise, a PO or customer saying "we accept this risk" cannot waive organizational standards, data laws, or clauses they lack authority to change.

### 12.3. Example Registration Acceptance Criteria

~~~gherkin
Feature: Free course registration

  Scenario: Valid registration and confirmation
    Given the learner is signed in
    And the course "Intro to Java" allows free registration
    And the learner has no active enrollment yet
    When the learner submits a course registration request
    Then the system saves one valid registration
    And the learner sees a clear registered status

  Scenario: Prevent duplicate active registrations on concurrent requests
    Given the learner is signed in
    And the learner has no active enrollment yet
    When two registration requests for the same course arrive concurrently
    Then the system does not create two active duplicate registrations
    And responses follow the agreed API contract

  Scenario: Persistence unconfirmed after timeout
    Given the service cannot yet confirm persistence
    When the learner submits a registration
    Then the UI does not falsely confirm registration succeeded
    And the learner has a reliable way to re-check status

  Scenario: Learner cannot access another learner's data
    Given account A is signed in
    And a registration belongs to account B
    When A attempts to access B's registration data
    Then the system denies access per authorization rules
    And does not disclose B's private details
~~~

Gherkin describes **expected behavior**, not executed tests; you still need test code, environments, data, and real test runs. Cross-check scenarios against scope, quality criteria, and data permissions.

## 13. Tracing Obligations to Evidence Without Turning the Backlog into Bureaucracy

In audited engagements, **traceability** proves promised duties were met. Yet writing ten separate forms per tiny edit kills fast feedback.

### 13.1. A Minimal Traceability Matrix

| Obligation / Criterion | PBI or Work Item | Technical Evidence | User Feedback | Acceptance Status |
| --- | --- | --- | --- | --- |
| C-01 Valid course registration | STORY-12 | Integration tests, DoD checks | Understands status? | Pending formal process |
| C-02 Duplicate-write protection | STORY-14 | Concurrency test, DB constraint checks | No duplicate status | Unconfirmed |
| C-03 Enrollment-based lesson access | STORY-17 | Authorization tests | Opens lesson on right account | Pending check |
| C-04 Progress reporting | STORY-22 | Report/reconciliation tests | Usable by admins? | Milestone not yet reached |

IDs and statuses are **illustrative**. Without formal audit mandates, keep linking lightweight; under strict audit regimes, meet exact applicable standards.

### 13.2. Harvest Evidence Produced Naturally During Work

Useful artifacts emerge naturally from daily engineering:

- Pull requests and review history.
- CI runs and test results.
- Acceptance examples and test reports.
- Business or contract decision logs.
- Authorized security/migration check outputs.
- Versioned deployment notes and release notes.
- User feedback logged and handled within data rules.

Never assume technical logs **automatically fulfill legal signature/form requirements**. Verify exact acceptance terms.

### 13.3. Avoid Two Extremes

- **Zero traceability:** Reaching acceptance unable to map PBIs to clauses.
- **Excess traceability:** Forcing heavy workflows per tiny task, stalling flow without adding assurance.

Design traceability around **decisions, risks, and obligations needing proof**.

## 14. Delivery Milestones, Payment Milestones, and Sprint Cadence Need Not Align

In Scrum, a Sprint is a fixed timebox of one month or less creating a **valuable, useful Increment**. Continuous Sprints support regular inspection and adaptation.

In procurement, buyers may accept or pay against **document milestones, system milestones, test gates, handovers, or legal conditions**. Payment milestones do not automatically fall at every Sprint boundary.

### 14.1. Three Distinct Calendars

| Calendar | Purpose | Example |
| --- | --- | --- |
| **Sprint / dev cadence** | Deliver Increments and learn regularly | Inspect an integrated slice every two weeks |
| **Contract milestone** | Prove signed deliverables and obligations | Deliver registration capability and test report on agreed date |
| **Payment / audit milestone** | Paperwork and disbursement conditions | Deliverable sign-off certificate, invoice approval per policy |

An Increment may be **Done before a contract milestone**, or only partially Done when the date arrives. Report **true status and manage risk**, never relabeling work to match a calendar.

### 14.2. Use Sprints to Retire Acceptance Uncertainty

Practical pattern:

1. For each contract milestone, list **required behaviors and evidence**.
2. Slice into small PBIs able to hit DoD early.
3. Verify behaviors and gather feedback every Sprint.
4. Track the remaining gap to acceptance criteria.
5. Escalate date/price/scope risks to authorities **while options still exist**, never on the last day.

### 14.3. Never Promise "Every Sprint Triggers Payment"

Unless terms specify incremental payouts, delivering a small Scrum Increment **creates no automatic billing right**. Where contracts allow staged acceptance and billing, structure evidence and slices accordingly with contract owners.

### 14.4. When Quality Falls Short on Milestone Day

Never alter DoD, skip tests, or present prototypes as compliant outputs just to clear paperwork. Instead:

- Verify what is genuinely Done.
- List missing criteria and impacts clearly.
- Check remaining permitted technical/capacity options.
- Propose date or handling adjustments under **real contract terms and authority**.
- Never claim acceptance or payout eligibility without valid authorization.

## 15. Collaborate Early During Procurement Preparation

Rigidity often starts **before coding**: specifications written as if every need, risk, and UI detail were already certain. Once signed, every discovery triggers heavy paperwork.

### 15.1. Separate Real Needs, Constraints, and Assumed Solutions in RFPs

| Content Type | Example | Helpful Clarification |
| --- | --- | --- |
| **Real need** | Learners must enroll and open lessons smoothly | Describe journeys, success/failure scenarios |
| **Mandatory constraint** | Data permissions, integration with existing auth system | State verification rules and owners |
| **Vendor selection criteria** | Security, ops, support capability | Specify required proposal evidence |
| **Assumed solution** | Must have three screens and one exact alert template | Ask if fixed requirement or adaptable design |
| **Unknowns** | Do learners need email or is in-app status enough? | Propose early validation if procurement rules permit |

Procurement files often need detail for legal or audit reasons. The aim is not telling buyers **to drop all criteria**, but clarifying **what must be guaranteed** vs. **what should be validated through use**.

### 15.2. Permitted Pre-Signing Activities

- Clarification sessions on user journeys and edge cases.
- **Official** vendor Q&A channels keeping competitive fairness intact.
- Prototypes or trials where rules permit and data liability is clear.
- Defining deliverable baselines alongside clarification rights.
- Planning interim preview checkpoints distinct from formal acceptance.
- Clarifying change-proposal workflows and approvers upfront.
- Agreeing on evidence storage, traceability, and access rights.

**In competitive tenders, private side chats with one bidder may be restricted.** Never open backchannels; use permitted Q&A, notices, or market engagement rules.

### 15.3. Never Commit to Unverified Capabilities

A vendor bid might promise "all integrations finish in two weeks" before seeing real APIs. Far better to state **assumptions, dependencies, and access prerequisites** within bid rules instead of false certainty.

If tenders demand fixed pricing amid high uncertainty, vendors must price risk or choose whether to bid; **Agile never erases contract risk just because spikes can run later**.

## 16. Post-Award: Collaborating Within Valid Change Bounds

Once awarded, procurement laws may bar renegotiating core terms—especially changes altering competitive fairness or purchasing authority.

**No universal list of "always allowed" changes fits every contract or jurisdiction.** Verify governing procedures.

### 16.1. What Teams Can Still Do Responsibly

1. Maintain continuous dialogue on **user behavior and quality risks**.
2. Clarify vague specs through authorized interpreters.
3. Test technical designs within **delegated implementation freedom**.
4. Split PBIs and reorder work internally **without harming commitments**.
5. Ship DoD-compliant Increments and collect evidence early.
6. Spot out-of-scope requests and **route via change control** rather than hiding them.
7. When a constraint creates deadlock, present facts and compliant options.

### 16.2. "Cannot Amend the Contract" Does Not Mean "Cannot React to Feedback"

Suppose the contract mandates a registration screen, and learners find the copy confusing. If adjusting labels, layout, status text, or ordering **stays within delegated design bounds without violating baselines**, improve it per agreed rules.

If learners ask for **installment-plan registration** outside scope, log it in the Product Backlog as a future candidate without committing delivery.

### 16.3. Change Control Should Not Just Say "No"

Contract managers help the Product Owner and Developers by:

- Identifying exact binding boundaries.
- Clarifying what evidence classifies a proposal.
- Explaining signers and approval steps.
- Surfacing permitted options instead of saying "change nothing."

Likewise, Agile teams should bring **problems, impact analysis, and cost/risk options**, rather than simply asking procurement to "be more Agile."

## 17. Designing Communication Cadence to Cut Contract Surprises

Collaboration never means multiplying meetings until Developers lack time to build Increments. Establish a **purpose-driven cadence with the right people, authority, and outputs**.

### 17.1. Sample Coordination Cadence

| Activity | Participants | Purpose | Useful Output |
| --- | --- | --- | --- |
| **Refinement** | PO, Developers, needed domain reps | Clarify PBIs and risks | Behavior examples, dependencies, open decisions |
| **Sprint Review** | Scrum Team, invited stakeholders | Inspect Increment and feedback | Value signals, questions, backlog updates |
| **Periodic contract check** | Contract/procurement, buyer/seller delegates | Review changes and binding milestones | Decisions, CR status, impact, approvers |
| **Quality / ops check** | Developers, test, security/ops | Check DoD, defects, data, risks | Evidence and remediation actions |
| **Event-driven escalation** | Specific decision authorities | Clear blockers, incidents, or milestone threats | Valid direction, effective date, owners |

Non-Scrum meetings are **supplementary coordination**, not new official Scrum events. If three meetings hear the exact same status update, redesign information sharing.

### 17.2. Close Discussions with Four Questions

1. **What was observed?** What evidence backs it?
2. **How does that shift forecasts or risks?**
3. **Which choices stay within current authority, and which escalate?**
4. **Who owns the next step, and when do we re-check?**

### 17.3. Logging "Who Said What" Is Not Enough—Log Decision Status

A note saying "client wants email added" misses:

- Feedback or formal request?
- Is email inside the signed baseline?
- What authority does the requester hold?
- Any cost, date, or quality impact?
- Investigating, awaiting sign-off, or approved?

**Receiving feedback differs from accepting a commitment.** Clear decision logs protect both client and vendor from misunderstandings.

## 18. Managing Disagreements Between User Value and Signed Scope

A classic clash:

> Business rep: "Learners can't use the current report; redesign it."
>
> Vendor: "That's out of scope; we won't do it."
>
> Procurement: "We can't amend the contract now."

Arguing purely over the word "scope" makes everyone **lose sight of the user problem**.

### 18.1. Three-Step Resolution Approach

**Step 1 — Verify the problem jointly:** Which task fails for learners or admins? How many cases, under what test conditions, with what impact? Does the product meet committed criteria?

**Step 2 — Separate solution classes:** Is it fixing a defect/ambiguity already covered, improving design in-scope, or adding a new deliverable? Is there a lower-change safe fix?

**Step 3 — Decide via authority:** In-scope items enter the Product Backlog by priority; obligation changes go through formal proposals, which may be denied or redirected.

### 18.2. Evidence-Based Dialogue

| Adversarial Framing | Collaborative Framing |
| --- | --- |
| "The customer keeps changing their mind." | "From trials, which step broke our initial journey assumption?" |
| "The vendor hides behind the contract." | "Which clauses does the output satisfy now, and how do we classify the gap?" |
| "Procurement just blocks Agile." | "Which daily clarifications can be delegated, and which require sign-off?" |
| "Users keep demanding new features." | "What underlying need drives this, and can existing scope satisfy it?" |
| "Build first, sign later." | "Can we test safely without incurring obligations before deciding?" |

### 18.3. Partnership Does Not Erase Power Asymmetry

Customers control payments; vendors control technical details; end users often have the quietest voice. During conflicts, maintain **transparency of facts, duties, and risks**—never pressuring someone to sign beyond authority or hiding defects to "keep the relationship smooth."

### 18.4. Never Promise Unapproved Changes

Helpful response:

> "We logged that learners need confirmation emails. We haven't confirmed yet whether this sits inside signed scope or requires an amendment. We'll check criteria, estimate impact, and route to authorized deciders; until confirmed, we cannot commit a delivery date for email."

Refusing unapproved promises **never means refusing to listen**.

## 19. Surfacing Risks and Assumptions Before They Turn into Disputes

Rigid contracts demand **early visibility of uncertainty**, especially dependencies outside Scrum Team control.

### 19.1. Minimal Risk and Assumption Log

| Risk or Assumption | Signal | Potential Impact | Action and Collaborators |
| --- | --- | --- | --- |
| Client identity API unready | No test env or integration contract | Delays registration, causes auth bugs | Request access, build verified contract mocks |
| Report template misses real workflow | Admins must export manually in trials | Output risks acceptance rejection | Clarify examples, check baseline, propose change if needed |
| Test environment holds sensitive data | Shared env lacks access controls | Privacy/security breach risk | Use synthetic data, request proper access rules |
| Contract milestone precedes integration readiness | Growing WIP/blocked time, red CI | Late acceptance or pressure to cut quality | Forecast, adjust plan, escalate early |
| Feedback giver lacks signing power | Scope changes arriving via private chat | Cost/liability disputes | Clarify authority, standardize decision channels |
| One clause read two different ways | Teams testing conflicting behaviors | Rework and acceptance disputes | Align examples, record authorized interpretation |

Risks need **owners, impact, and mitigations**—not red/amber/green tags alone.

### 19.2. Separate Fact, Assumption, and Forecast

**Fact:** "Integration environment access has not been granted as of today."

**Assumption:** "We expect environment access before next Sprint."

**Forecast:** "If access misses date X, integration tests likely miss DoD on schedule."

**Decision:** "Need authorized owner to confirm provisioning date or approve an alternative."

Never present a forecast as certainty or turn an assumption into a contractual guarantee.

### 19.3. Escalating Milestone Risk Early Is Not "Reporting Failure"

Trustworthy Agile teams say "this milestone is at risk" while time remains to adjust scope and options. Punishing early warnings trains people to hide blockers until launch day.

This is a **collaboration culture and governance issue**, not merely estimation skill.

## 20. Data, Security, and Access Control During Customer Trials

Clients often want trials on real data for realistic feedback, yet procurement programs bind accounts, data usage, storage, cybersecurity, and third parties.

### 20.1. Pre-Trial Verification Questions

- Who has permission to join, access the environment, and view data?
- Does trial data include personal information?
- Can synthetic or properly anonymized data be used instead?
- Who holds authority to provision accounts, change roles, and export logs?
- Does the trial require notices, consent, or security review?
- May screenshots/recordings be stored or shared, and for how long?
- Are feedback channels safe from leaking other learners' data?

**A customer inviting a user into a session does not automatically authorize any data collection, recording, or processing.**

### 20.2. Sprint Review Is No Reason to Put Production Data in Staging

Without explicit authorization for real data, prefer representative synthetic data to verify behavior. Any use of live data must follow applicable policies and approvals.

### 20.3. Collaboration Tools Also Require Controls

Never paste contracts, financial terms, learner records, or sensitive configs into unapproved chats, unauthorized trackers, or unvetted AI tools.

Effective collaboration runs through **approved access channels**, never by bypassing controls for convenience.

### 20.4. Mandatory Security Fixes Are Not "Optional Scope Creep"

If a serious authorization flaw appears, fix it per applicable security mandates and authority while reviewing contractual impact. Never label mandatory protection "out of scope" to leave active harm unaddressed.

## 21. Scrum in Customer–Vendor Relationships

Scrum clarifies **accountabilities, artifacts, and commitments**, yet **never defines legal signing authority**.

### 21.1. Product Owner Needs Real Product Authority, Not Scribe Duty

The Product Owner owns maximizing product value and effective Product Backlog management. Ordering, Product Goal alignment, and value calls need organizational backing within Scrum bounds.

If tiny priority tweaks require layers of managers without delegation, a nominal PO cannot perform the accountability. Organizations should clarify:

1. Authority to **manage the Product Backlog**.
2. Authority to **triage feedback and issue clarifications**.
3. Boundaries against **contract amendment and budget authority**.
4. Fast escalation paths for decisions exceeding delegated limits.

### 21.2. When Vendor and Customer Share One Scrum Framework

Developers from a vendor and a Product Owner from the customer can work together when organizational alignment and real authority exist. Never assume **contract org charts automatically match a Scrum Team**.

Preserve:

- A Scrum Team with skills to deliver DoD-compliant Increments.
- Developers self-managing execution and Sprint plans.
- Product Owner holding value direction and Product Backlog order.
- Scrum Master supporting Scrum effectiveness and clearing impediments.
- Contract/procurement terms governed by authorized roles.

### 21.3. Sprint Goal and Product Goal Do Not Override Contract Baselines

**Product Goal** commits the Product Backlog; **Sprint Goal** commits the Sprint Backlog; **DoD** commits the Increment. These anchor transparency and value focus.

Yet when binding clauses stipulate separate outputs, hitting a Sprint Goal does not automatically satisfy a contract milestone.

### 21.4. In-Sprint Adjustments

Scrum allows **clarifying and renegotiating scope with the Product Owner as learning occurs**, provided **quality never drops** and changes never endanger the Sprint Goal.

If scope adjustments affect contractual duties, **contractual approval is also required**. Backlog negotiation and contract amendment interact yet remain distinct.

### 21.5. The Product Owner Cannot "Sign Off" Skipping DoD

If duplicate-registration bugs remain open against DoD, a PBI cannot count as an Increment Done just for a client demo. Quality exceptions require checking mandatory standards and valid authority; **never falsify Done status**.

## 22. Kanban, XP, and Lean Reduce Friction Inside Fixed Bounds

Even when contracts cannot budge, **internal delivery mechanics** can improve inside permitted bounds.

### 22.1. Kanban — Expose Flow and Decision Queues

Sample workflow:

~~~text
Product Backlog
   -> Clarify in scope
   -> Developing
   -> Review / CI
   -> Integration testing
   -> Done per DoD

Parallel track:
   Proposal needing contract change
   -> Awaiting authority / impact review
   -> Approved or rejected
   -> If approved, update baseline and backlog
~~~

Never blend "Awaiting contract approval" into "Developing" or hide it to fake low WIP. Define clear boundaries while avoiding turning unapproved ideas into committed PBIs.

Useful metrics:

- **WIP:** Started items not yet Done.
- **Work Item Age:** Which items sit longest, and at which step?
- **Cycle Time:** Elapsed time for Done items.
- **Throughput:** Items truly Done per period.
- **Decision latency:** Time from complete change proposal to authorized decision.
- **Blocked time:** Time stalled on contracts, data, reviews, or environments.

If a decision sits in procurement, coding faster will not clear that queue. **Make bottlenecks visible and resolve them directly.**

### 22.2. XP — Improve Correctness Within Constraints

| Practice | Value Under Rigid Requirements | Caution |
| --- | --- | --- |
| **Test-Driven Development** | Clarifies examples and catches drift early | Does not replace contract or full integration tests |
| **Continuous Integration** | Cuts merge conflicts across concurrent work | Green CI only proves configured checks |
| **Pair programming / review** | Aligns understanding of contract/domain rules | Still keep required specialist reviews |
| **Refactoring** | Lowers cost of safe adjustments on feedback | Never alter committed behavior silently |
| **Small releases** | Delivers slices and learns early | Must satisfy DoD and release policies |
| **Simple design** | Avoids premature complexity | Never drop data/safety standards |

### 22.3. Lean — Optimize Whole-Stream Flow

If a contract mandates three valid approvals, you cannot unilaterally delete them. Yet teams can:

- Submit complete, accurate packets the first time.
- Generate evidence continuously during build.
- Spot data/audit dependencies early.
- Automate repeatable checks where **permitted**.
- Prevent rework caused by conflicting requirement interpretations.
- Limit WIP so decision queues are not flooded at once.

Lean optimization is not "delete all controls," but **cutting waits and non-value rework while protecting real duties**.

## 23. A "Two-Track" Pattern for Constrained Projects

Under rigid contracts, teams often coordinate **two parallel tracks**:

1. **Product learning and delivery track:** Product Goal, user research, Product Backlog, Sprints, DoD, feedback.
2. **Obligation governance track:** Contract baseline, change control, approvals, acceptance evidence, milestones, payments.

### 23.1. Keep the Two Tracks Connected, Not Isolated

~~~mermaid
flowchart TD
    A["Users and customers"] --> B["Problem/outcome to learn"]
    B --> C["Product Backlog and Done Increment"]
    C --> D["Behavioral and quality feedback"]
    D --> B
    D --> E{"Affects baseline?"}
    E -->|"No"| F["Decide within product authority"]
    F --> C
    E -->|"Yes / unclear"| G["Assess and route change approval"]
    G --> H{"Approved per process?"}
    H -->|"Yes"| I["Update duties, plan, backlog"]
    I --> C
    H -->|"No"| J["Hold current commitment; pick compliant option"]
    J --> C
    C --> K["DoD / acceptance evidence per scope"]
    K --> L["Authorized acceptance signer"]
~~~

**One Review session can feed both tracks**, without automatically altering baselines or granting legal sign-off.

### 23.2. Avoid Open-Ended "Discovery"

User discovery is valuable, yet contracts carry finite budgets and dates. Every discovery effort needs:

- Specific risk question.
- Permitted timebox/scope.
- Lawfully collectible data.
- Expected evidence.
- Decision it could change.

An aimless prototype easily turns into unapproved scope consuming capacity without advancing obligations.

### 23.3. Feedback Must Drive Concrete Decisions

After discovery, choose **keep, clarify, adjust in-bounds, or submit a formal change**. Leaving findings in a permanent "review later" pile reduces Agile to suggestion-box theater.

## 24. End-to-End Scenario: 12-Week Online Learning Platform Contract

### 24.1. Fictionalized Facts

A training body signs a **12-week, fixed-budget** contract with six baseline deliverables:

| Ref Code | Illustrative Baseline Deliverable | What Must Be Verified |
| --- | --- | --- |
| H-01 | Free course registration and status confirmation | Zero duplicates, clear status, proper permissions |
| H-02 | Open first lesson and track progress | Authorized learner access, zero progress loss |
| H-03 | Course catalog management | Accurate listings and availability states |
| H-04 | Admin progress reporting | Consistent data per signed criteria |
| H-05 | Account admin and role permissions | Zero cross-user data leaks |
| H-06 | Testing, docs, and handover | Evidence per acceptance criteria |

Final milestones and acceptance rules are fixed in the contract. Delivery uses two-week Sprints. **All codes and milestones here are educational examples**, not a real contract.

### 24.2. Feedback After Two Sprints

Testing the registration Increment reveals:

- Happy-path registration works.
- Learners struggle to spot the link to the first lesson.
- Timeout testing shows misleading success confirmation.
- A client business rep wants to replace H-04 with a personalized course-recommendation dashboard.
- Procurement states **no approval exists to alter H-04**.

The team handles **four distinct signal types**:

| Finding | Initial Classification | Sensible Next Step |
| --- | --- | --- |
| Timeout causes false success UI | Potential **defect** against reliable status / DoD | Reproduce, fix, test, verify obligation |
| Learners miss first-lesson link | Check whether inside H-01/H-02 or new design | Clarify with PO and scope authorities |
| Personalized dashboard replacing H-04 | Likely **deliverable substitution** | Impact analysis, change control; keep H-04 active |
| Acceptance milestone not yet due | Does not block early user feedback | Demo per Sprint; never mark legally accepted |

### 24.3. Adjusting Backlog Without Hiding Obligations

The Product Owner prioritizes in-scope PBIs ensuring **reliable registration and lesson start**. Developers slice:

1. Accurate timeout handling and registration state.
2. Concurrent-request and authorization testing.
3. Clearer first-lesson entry within confirmed scope.
4. Log the dashboard request as **pending scope decision**.
5. Keep H-04 on the obligation tracker until formally amended.

If workload threatens the final milestone, escalate **forecasts and options** to authorities—never quietly delete H-04.

### 24.4. Responsible Status Update

> "After two Sprints, registration has a testable Increment, yet timeout handling fails quality criteria and is not Done. Learner observation showed the first-lesson link needs clarifying against H-01/H-02. Replacing H-04 with a new dashboard affects the baseline and is awaiting change assessment; until approved, H-04 remains active commitment. We will share test results and milestone impact options for authorized decision."

This update avoids blame, refuses to mark "nearly done" as Done, and never surprises the client.

### 24.5. Three Decision Branches for the Personalized Dashboard

**Branch A — Change rejected:** Vendor delivers H-04 per baseline; dashboard idea stays logged for future consideration if allowed.

**Branch B — Valid amendment approved:** Update binding docs, acceptance criteria, price/dates if affected, and linked PBIs. Build only after effective approval is confirmed.

**Branch C — More data needed:** Build a bounded prototype **within permitted rights and capacity**, estimate impact, and re-submit. Never treat exploration as a delivery commitment.

## 25. Second Scenario: A "Tiny" Request Triggering Big Shifts

Client requests:

> "Just add a 'Complete Course' button so admins can mark learners graduated. One day should cover it, right?"

On screen, a button looks tiny. Underneath lie major questions:

- Who is authorized to mark completion?
- Does completion carry **legal/business standing** tied to certificates?
- Can learners dispute or reverse statuses?
- Must audit logs capture who changed it and when?
- Does it affect grades or signed reports?
- Does historical data need migration?
- Does this belong to H-02/H-04 or constitute new scope?

**Never size change scope by the size of a UI button.**

### 25.1. Proper Handling Sequence

1. Capture the business behavior and decision the button represents.
2. Check signed scope and related acceptance criteria.
3. Analyze data, permissions, audit trails, and UI/API/report impacts.
4. Classify: in-scope, valid clarification, or change request.
5. If out of scope, await authorized approval before committing.
6. Once authorized, add tests and DoD/acceptance evidence.

### 25.2. Resisting "People-Pleasing Estimates"

Asked mid-meeting, a Developer might blurt "one day" before knowing certificate rules. Respond instead:

> "The UI piece looks small, yet we must verify permissions, data impact, and completion rules before giving a reliable forecast. We'll return with scope classification, dependencies, and options for authorized review."

That is professional collaboration, not stalling.

## 26. Measuring Collaboration and Governance to Prove Real Improvement

Avoid measuring success by meeting counts, CR counts, or story points. **Measure to answer governance questions and guide decisions.**

| Governance Question | Candidate Metric / Signal | Responsible Interpretation |
| --- | --- | --- |
| Is feedback arriving early? | Time from Increment Done to observation/feedback | Speed isn't enough; check feedback quality |
| Are scope decisions bottlenecked? | Pending CR age, decision turnaround time | Segment by authority tier and complexity |
| Is misunderstanding rework falling? | Rework count/cost tied to spec reinterpretation | Record honestly; never punish reporting |
| Are obligations on track? | Baseline evidence completion, milestone risks | Never count internal tasks as accepted outputs |
| Is integration quality solid? | Acceptance bugs, escaped bugs, CI/DoD rates | Low bug reports alone never prove quality |
| Are users getting value? | Task success, activation, defined usage outcomes | Measure by cohort/context; clicks != value |
| Is work stalling in queues? | WIP, Work Item Age, Cycle Time, blocked time | Never rank individuals with flow stats |
| Are cost/risk transparent? | Explained plan-vs-actual variance, timely calls | Never convert forecasts into fake guarantees |

### 26.1. Example Change-Decision Lead Time

Suppose five CRs take from **complete packet submitted** to **authorized decision**:

~~~text
2, 3, 5, 8, 12 business days
~~~

Median is **5 business days**; max is **12 days**. Ask: which CRs waited longest, due to multi-tier sign-offs, incomplete packets, or security reviews? **Never jump to "approvers are slow."**

Do not compare a complex security CR against a simple wording change. Segment by **change class and authority**.

### 26.2. When Optimizing Metrics Backfires

- Pressuring **fewer CRs** drives unapproved scope underground or into verbal deals.
- Pressuring **zero approval time** skips mandatory checks.
- Forcing **formal acceptance every Sprint** when contracts forbid it creates invalid records.
- Pressuring **higher story points** tempts dropping DoD or inflating estimates.
- Pressuring **fewer reported bugs** suppresses defect logging.

Keep guardrails on **compliance, quality, safety, data rights, and user outcomes**.

### 26.3. Use Data to Improve Policy on Evidence

If CRs bounce for missing impact details, improve **submission checklists** and early syncs. If waiting stems from a mandatory legal sign-off, build that lead time into plans rather than deleting the sign-off.

### 26.4. Avoid Claiming Causality from Before/After Snapshots

If median approval drops from 8 to 4 days after a cross-team workshop, **the workshop didn't necessarily cause all of it**: CR mix, meeting calendars, or approver availability may have shifted. Check distributions, complexity, and multiple periods.

## 27. Common Misconceptions When Agile Meets Rigid Contracts

**1. "Agile values collaboration so contracts don't matter."** False: Agile values do not erase signed duties or formal procedures.

**2. "Fixed contracts prohibit gathering user feedback."** False: teams can observe, clarify, and refine within scope while routing beyond-scope changes properly.

**3. "If the Product Owner agrees, the SOW is amended."** The PO owns product priorities; SOW amendment requires legal/delegated authority.

**4. "Clients liked the trial, so legal acceptance is complete."** Sprint Reviews and usability tests never substitute for contractual acceptance records and signers.

**5. "Increment Done means the vendor gets paid immediately."** Payment follows contract clauses and paperwork, not Scrum labels.

**6. "Contract specifies features, so acceptance criteria aren't needed."** Concrete examples expose ambiguity and enable verification within contract bounds.

**7. "All feedback is scope creep."** Feedback frequently uncovers defects or vague wording already inside commitments.

**8. "All feedback is included because it's the same product."** New integrations or capabilities may require formal contract amendments.

**9. "Swapping equal story points is fine."** Estimation points grant zero legal right to substitute signed deliverables.

**10. "Fixed price/time lets us swap scope freely."** Scope may also be binding; verify actual terms.

**11. "Fixed-scope contracts should skip Sprint Review."** Early inspection prevents building the wrong thing; Review need not equal formal acceptance.

**12. "Having a CR means Agile failed."** Transparent change control is responsible collaboration under constraints.

**13. "Change requests only need a team chat message."** Binding changes require the format and signers defined by governance.

**14. "Build first and bill later."** Risks uncompensated work or breaching procurement laws.

**15. "One tiny button won't affect the contract."** UI size never reflects business, data, safety, or acceptance impact.

**16. "If terms are unclear, just assume."** Confirm high-impact clauses with authorized specialists.

**17. "Procurement sets every PBI priority."** Separate purchasing governance from Product Owner backlog accountability.

**18. "PO can't amend contracts, so PO can't run the backlog."** Delegate in-scope backlog ordering while keeping clear escalation for contract shifts.

**19. "Meeting the Sprint Goal fulfills contract clauses."** Sprint Goal commits the Sprint Backlog, not legal acceptance.

**20. "Mark undertested PBIs Done to protect the milestone."** Definition of Done protects Increment quality; quality never drops mid-Sprint.

**21. "Authorization tests can wait until after launch."** Data protections must meet applicable standards before exposure.

**22. "Production demos require real production data."** Demos and trials need proper authorization; synthetic data is often safer.

**23. "The Product Backlog must mirror every SOW line verbatim."** Keep obligations traceable while organizing work around value and adaptability.

**24. "Traceability requires separate manual spreadsheets."** Reuse CI, test, and PR trails while confirming formal record requirements.

**25. "Zero-cost changes need no approval."** They can still alter obligations, dates, data rights, or acceptance terms.

**26. "If procurement says no, value stops."** Optimize inside baseline, raise quality, and log future needs for subsequent phases.

**27. "Only integrate at billing milestones."** Early integration retires risk regardless of payout schedule.

**28. "Customers see everything because they pay."** Personal data and secrets remain bounded by privacy and security policy.

**29. "More client meetings prove better collaboration."** Decision quality and blocker removal matter more than meeting volume.

**30. "Slow CR approvals mean poor approvers."** Risk depth, missing analysis, multi-tier rules, or statutory duties may drive duration.

**31. "Throughput forecasts are binding delivery dates."** Historical flow carries uncertainty and never alters contract dates alone.

**32. "Flagging schedule risk early shows weakness."** Early warnings preserve lawful options and reduce late shocks.

**33. "Vendors must say yes to all requests to keep goodwill."** True partnership states risks, value, bounds, and authority clearly instead of making baseless promises.

**34. "Buyers can bend tender rules for informal expert previews."** Procurement must respect fair competition and official channels.

**35. "Warranty periods let us defer defects past acceptance."** Triage bugs, mandatory quality, warranty, and incidents by real obligations and risk—never hide flaws.

**36. "A friendly Review guarantees no future disputes."** Preserve authorized decisions and objective pass evidence, never relying on warm feelings.

## 28. Case Exercise A: Swapping Deliverables Near a Contract Deadline

An enterprise buys an online learning platform with **12 weeks, fixed price, and six deliverables H-01 to H-06** per Section 24. End of week four, user observation shows registration copy confuses learners. Client business reps ask to:

1. Fix confirmation copy and first-lesson link immediately.
2. Drop admin report H-04 to build a course-recommendation dashboard.
3. Add learner confirmation emails.
4. Call every feature "partially accepted" after each Sprint Review.

Current facts:

- Contract manager has not approved swapping H-04.
- A timeout bug makes UI report false success.
- Team can build non-PII prototypes in an approved sandbox.
- Contract has formal change procedures with **no fixed turnaround SLA**.
- Product DoD includes integration tests and applicable data-access checks.

### Questions

1. Classify the four requests and timeout bug into **clarification / defect / in-scope improvement / change needing approval**; list what needs verification.
2. What can the Scrum Team prioritize **immediately** without rewriting the baseline?
3. Why can't H-04 be dropped simply because PO and users prefer recommendations?
4. What value does Sprint Review hold if formal acceptance only happens at milestones?
5. Who must participate in replacing H-04, and what impacts could arise?
6. With two weeks to an interim milestone, how should risks be reported without false certainty?
7. Give a **Gherkin** or test example for the timeout bug.
8. If the dashboard is approved, which records must update?
9. If rejected, how can the team still learn about user needs?
10. Draft a brief client update separating feedback, Done status, and scope decisions.

### Solution Guidance

**Q1:** Timeout false-success is likely a **defect** against reliable confirmation and DoD; fix and test it. Copy/link fixes may be in-scope clarifications/improvements within H-01/H-02—verify against criteria. Swapping H-04 alters signed deliverables—requires change control. Emails likely expand scope unless baseline covers them. Per-Sprint acceptance changes contract mechanics if unspecified—verify with authorities.

**Q2:** Reproduce/fix timeout, run auth tests, clarify registration/open-lesson flows, slice by value, and gather permitted Review feedback. If allowed, prototype safely without promising out-of-scope delivery.

**Q3:** PO owns value and backlog ordering, yet lacks automatic authority to drop signed contract deliverables. Never equate backlog ordering with rewriting contracts.

**Q4:** Review inspects Increments, learns from users, and adapts the Product Backlog; it **never equals legal acceptance**, though evidence can support later acceptance.

**Q5:** PO/business, Developers/vendor for impact sizing, plus contract/procurement/legal/sponsor per authority. Impacts span price, dates, tests, data, ops, acceptance rules, and IP/usage rights.

**Q6:** State what meets DoD vs. gaps, blockers, assumptions, baseline options, and CR items. Avoid "90% on time" without grounded models.

**Q7:** When API save confirmation is missing, UI **must not claim definite success** and must offer status lookup. Test real timeout behavior with safe test data, not just happy-path unit mocks.

**Q8:** Amendment record and effective date, H-04 baseline, acceptance criteria, milestone/price adjustments, backlog, integration plan, tests, docs, and role duties.

**Q9:** Log future demand, run authorized prototypes, test usability of existing reports, or refine unconstrained areas—never alter H-04 unilaterally.

**Q10 — Illustrative notice:**

> "Observation showed learners misread status and miss the first lesson; we are checking these improvements against H-01/H-02. Timeout handling fails DoD and is not yet Done; Developers are prioritizing fixes and tests. Requests to swap H-04 for a dashboard, add emails, and alter acceptance rules await scope/authority review; with no baseline amendment yet, those changes remain uncommitted. We will share options and impacts for authorized decision."

## 29. Case Exercise B: Competitive Procurement and User Feedback

An organization is **pre-award** on an online learning tender. Draft RFP specs mandate confirmation emails after registration, though early surveys suggest learners prefer instant in-app status.

A prospective bidder offers a private session with business reps to:

- Demo their prototype.
- Propose dropping email to lower bid price.
- Preview unreleased scoring criteria.

Procurement worries private sessions **violate competitive tender fairness**.

### Questions

1. Why is the vendor's offer risky despite potential UX insights?
2. How can buyers gather user feedback while preserving fair channels and authority?
3. Separate the outcome goal from the assumed email solution.
4. List three questions to clarify via **permitted channels** before locking specs.
5. If email is legally mandated under current rules, can it be dropped casually?
6. If the RFP is already published and amended, what precautions apply?
7. How should bidders respond when lacking real integration APIs/sandboxes to estimate?
8. Post-award, can the Product Owner swap email for in-app status unilaterally?

### Solution Guidance

**Q1:** Private meetings risk unfair information advantage, bypassing official channels, or breaching procurement law. Product learning never overrides tender legality.

**Q2:** Run buyer-led user research under proper authority; publish requirements, formal Q&As, or permitted market briefings equally to all bidders. Ensure fair invitation and scoring for any demos.

**Q3:** Outcome: "learners know enrollment status and start learning smoothly"; email is one **specific mechanism**. Alternatives exist, constrained by mandatory requirements.

**Q4:** E.g., Is email a mandatory legal/business duty or a suggested design? What proves "learner was notified"? If email fails, how are registration status and notice obligations handled?

**Q5:** No. Comply with binding duties; changes require formal procedure and authority, which may not allow removal.

**Q6:** Follow applicable addendum/publication and equal-treatment rules; never leak key info to one bidder. This lesson does not replace legal/procurement counsel.

**Q7:** State assumptions, information limits, integration risks, and verification prerequisites; avoid false certainty from prototypes.

**Q8:** Not automatically. PO can prioritize, clarify, and propose, yet altering signed deliverables requires contract review and authorized sign-off.

## 30. Case Exercise C: Milestone Near, Quality Incomplete

In the final Sprint before acceptance, registration passes happy-path checks, yet:

| Item | Illustrative Status | Risk |
| --- | --- | --- |
| Normal registration | Basic test passes | Full flow unverified |
| Concurrent requests | Integration test fails | Duplicate Active records possible |
| Save timeout | UI says success despite unconfirmed write | Learners misled on status |
| Account permissions | Bug exposes other accounts' records | Data exposure risk |
| Admin reports | Milestone test suite incomplete | Missing acceptance proof |
| Handover docs | Partially drafted | Incomplete against assumed specs |

A commercial rep proposes "sign internal acceptance now and fix under warranty." The vendor fears delayed payment otherwise.

### Questions

1. Can the software be called Done just because happy path works?
2. Which risks require safety remediation before live user data?
3. If the customer wants to accept risk, who decides and what bounds hold?
4. What should the Scrum Team present at Sprint Review?
5. If contracts allow conditional acceptance or defect cure, who verifies applicability?
6. Can one Done Increment slice launch early?
7. List three items required in a milestone risk report.
8. Why separate "fixed," "meets DoD," and "accepted"?

### Solution Guidance

**Q1:** No. Without meeting applicable DoD criteria, work is not an Increment Done. Happy path proves neither authorization, data integrity, nor full integration.

**Q2:** Authorization and data consistency demand risk-first remediation; never expose real learner data without valid controls. Active incidents require immediate authorized response.

**Q3:** Contractual, security, privacy, and governance authorities decide within permitted bounds. No verbal nod waives statutory duties or mandatory standards; check exact terms.

**Q4:** Show clearly what meets DoD vs. trials, open defects and impacts, remediation options, and facts informing Product Backlog adaptation. Never present unfinished work as Done.

**Q5:** Contract managers, procurement/legal, and designated acceptance signers per rules—never assume "conditional acceptance" or warranty fixes are valid without verification.

**Q6:** Only when that slice **meets DoD and relevant release/contract terms permit**, checking dependencies and confusion risks. Never hide safety bugs behind flags.

**Q7:** Unmet evidence, affected scope/users, forecasts and assumptions, remediation options with decision rights, and next review gate.

**Q8:** "Fixed" is a technical edit possibly awaiting verification; "meets DoD" is Scrum Increment readiness; "accepted" is a contractual legal state. Mixing them breeds disputes.

## 31. Practice Template: Logging Feedback and Decisions Under Proper Authority

Teams can use a brief **Decision & Change Brief** for workflow coordination—**not automatically replacing official legal forms**.

~~~text
Record ID:
  ...

Feedback source / date:
  ...

Affected users or teams:
  ...

Observed issue and evidence:
  ...

Outcome to improve:
  ...

Related obligation / baseline / criteria:
  ...

Initial classification:
  [ ] Defect vs. existing obligation
  [ ] Clarification or in-scope design
  [ ] Execution reordering
  [ ] Scope / price / date / acceptance change
  [ ] Unclear, needs verification

Candidate options:
  A. Keep obligation, improve execution:
     ...
  B. Adjust within permitted scope:
     ...
  C. Propose formal change request:
     ...

Estimated impact (with assumptions):
  Cost / capacity:
  Dates / milestones:
  Quality & DoD:
  Security / data rights:
  Dependencies:
  Acceptance / payment:

Authorized decision-makers / participants:
  ...

Status:
  [ ] Gathering info
  [ ] Awaiting scope confirmation
  [ ] Awaiting formal decision
  [ ] Approved per binding record
  [ ] Rejected
  [ ] Completed and verified

Decision, rationale, effective date:
  ...

PBIs / evidence / docs to update:
  ...

Owner and review date:
  ...
~~~

### 31.1. Brief Filled Example for Email Request

> **Feedback:** Learners want confirmation emails.  
> **Problem:** In-app, learners aren't sure registration finished and struggle to relocate status.  
> **Baseline:** H-01 mandates status confirmation; no clear email duty seen in reviewed docs.  
> **Classification:** Scope unverified; likely scope addition.  
> **Option A:** Clarify in-app status per H-01 and test timeout handling.  
> **Option B:** Test email concepts using synthetic data inside permitted scope.  
> **Option C:** Propose adding email, size impact, seek contract approval.  
> **Status:** Uncommitted for email; awaiting authorized scope confirmation.  
> **Guardrails:** Never use learner data unlawfully; protect DoD and account permissions.

### 31.2. Short Customer–Vendor Workshop Agenda

| Illustrative Slot | Topic | Expected Output |
| --- | --- | --- |
| 0–10 min | Observed user behavior and problem | Shared facts before picking solutions |
| 10–20 min | Check obligations, acceptance criteria, DoD | Clear in-scope vs. uncertain items |
| 20–30 min | Options and impacts | Cost/date/quality/risk trade-offs |
| 30–40 min | Authority and decision steps | Immediate actions vs. CR items |
| 40–45 min | Summary and review checkpoint | Zero vague verbal promises |

Durations are **examples**, not mandatory Scrum events. Active safety incidents require immediate response, never waiting for a workshop.

### 31.3. Suggested Working Agreement

> "We inspect Increments and listen to users regularly. Every piece of feedback is logged as a problem and option, never an automatic commitment. The Product Owner and Developers clarify and prioritize within delegated bounds; changes touching contracts, budgets, acceptance, or data rights route to authorized owners. We never mark non-DoD work Done, never treat demos as legal acceptance, and never ship outside approved authority. When milestone or quality risks appear, all sides surface facts and options early."

## 32. Checklist for Collaborating Under Rigid Procurement

### A. Understand Constraints Before Deciding

1. **Obligations:** Does the team know which documents truly bind the project?
2. **Baseline:** Are scope, price, dates, quality, and acceptance criteria clear?
3. **Precedence:** Where documents conflict, did authorities clarify instead of guessing?
4. **Authority:** Who clarifies requirements, orders the backlog, amends contracts, and signs acceptance?
5. **Procurement:** Are channels, fairness, and records compliant with tender rules?
6. **Data:** Are access rights, recordings, user data retention, and collaboration tools governed?

### B. Collaborate and Surface Issues Early

7. **Users:** Can the team reach real users within permitted bounds?
8. **Outcomes:** Do discussions focus on user results, not screen lists alone?
9. **User stories:** Are success, error, and edge examples clarified cleanly?
10. **Reviews:** Is working software inspected regularly rather than waiting until project end?
11. **Distinctions:** Are prototypes, unfinished items, and Done Increments clearly separated?
12. **Feedback:** Does the team record evidence rather than only solution demands?
13. **No false promises:** Is feedback captured without silently becoming a delivery commitment?

### C. Classify and Decide Changes

14. **Feedback class:** Defect, clarification, in-scope design, or obligation change?
15. **Impact:** Have cost, dates, quality, data, dependencies, and acceptance been assessed?
16. **Options:** Were in-baseline options checked before requesting contract amendments?
17. **Change control:** Do beyond-authority items route properly to signers?
18. **Timing:** Is out-of-scope commitment held until valid approval?
19. **Records:** Are written approvals and effective dates properly filed?
20. **Traceability:** Are baselines, Product Backlog, tests, and docs synced afterward?
21. **If rejected:** Does the team return to compliant options without burying user needs?

### D. Quality, Delivery, and Acceptance

22. **DoD:** Does every item called Done meet full quality bars?
23. **Safety:** Are security, account permissions, data rules, and duties preserved?
24. **Integration:** Are UI/API/data and failure paths properly tested?
25. **Release:** Are release criteria distinguished from DoD?
26. **Acceptance:** Are contract signers and proof clearly defined?
27. **Payment:** Never infer billing rights from demos or Done flags?
28. **Milestones:** Are risks spotted early enough to prepare options?
29. **Forecasts:** Are targets, assumptions, forecasts, and commitments separated?

### E. Measure and Improve the Relationship

30. **Blocked time:** Does the team see where tech, access, or contract waits occur?
31. **Decisions:** Is CR turnaround reviewed by complexity and authority tier?
32. **Rework:** Is rework from late requirement misunderstanding tracked?
33. **Outcomes:** Do shipped deliverables connect to real user experience?
34. **Guardrails:** Is speed never bought by dropping DoD or hiding bugs?
35. **Transparency:** Can obligation status be tracked without turning the backlog into bureaucracy?
36. **Alignment:** Do users, PO, Developers, and contract owners understand next steps?
37. **Improvement:** Does the team remove lawful queues/dependencies instead of hitting the same wall repeatedly?

## 33. Summary: Collaborate to Learn Fast, Govern to Commit Responsibly

Agile is not limited to flexible-contract environments. Under rigid procurement and fixed contracts, Agile values still help teams **spot risks early, understand users, integrate continuously, and avoid rework**. Yet adaptation must occur **within scope, under proper authority, and transparently with real obligations**.

| Failure-Prone Approach | Responsible Collaboration |
| --- | --- |
| Read contract only; meet users at final acceptance | Use permitted Sprint Reviews/prototypes/surveys for early feedback |
| Swap deliverables unilaterally because they feel better | Present impact and request formal amendments when needed |
| Reject every comment as out of scope | Separate defects, clarifications, in-bounds tweaks, and scope shifts |
| Treat PO verbal agreement as a contract amendment | Keep Product Backlog authority distinct from legal signing power |
| Report finished tech tasks as a complete product | Verify Increments via DoD and map against obligations |
| Treat Sprint Review as formal acceptance | Distinguish product inspection from contractual acceptance |
| Wait until final milestone for integration tests | Deliver vertical slices, CI, acceptance tests, and continuous proof |
| Hide schedule or defect risks to keep peace | Escalate early with facts, forecasts, assumptions, and options |
| Drop decisions in chat and forget them | Record authority, decision, baseline link, effective date, and owner |
| Treat procurement as the enemy | Partner to cut queues within mandatory rules |
| Optimize CR count or story points | Track decision latency, quality, risk, and user outcomes |
| Cut DoD or safety to hit acceptance | Protect quality; escalate unfeasible trade-offs to authorities |

**Remember:** A productive loop is **Listen to customers → Observe real behavior → Clarify needs and obligations → Classify changes by scope/authority → Deliver small DoD-compliant value slices → Gather feedback and evidence → Decide/adapt lawfully → Keep improving**. Within **AGILE_DEVELOPMENT**, Scrum keeps Product Goal, Product Backlog, Sprint Goal, and Increment/DoD crisp; Kanban exposes WIP and decision queues; XP drives testing, integration, and refactoring for safe fixes; Lean cuts rework and non-value handoffs. **Customer collaboration does not mean skipping negotiation or contract procedures; it means using shared understanding and evidence so all sides make sound commitments, authorized changes, and trustworthy software.**
