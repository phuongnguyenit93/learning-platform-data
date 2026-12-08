# Finding Hidden Business Decisions in Spreadsheets, Forms, and Manual Processes

In many organizations, business rules do not sit neatly inside a specification document. They may be scattered across Excel formulas, dropdown options in forms, cell background colors, handwritten instructions, email approval steps, and the experience of a veteran employee. When new software is built, these details are often dismissed as administrative workarounds. In reality, they may contain decisions that alter customer entitlements, costs, risks, or how work is processed.

In the **Domain Discovery** section of `DOMAIN_DRIVEN_DESIGN`, the goal is to translate domain understanding into a model and shared language between domain experts and the development team. The module description emphasizes both strategic design — such as subdomains, bounded contexts, and context maps — and tactical design — such as entities, value objects, aggregates, repositories, and domain events. To arrive at those models, developers need to understand how the organization actually makes decisions. This article shows how to trace decisions hidden in spreadsheets, forms, and manual processes, and turn findings into verifiable, modelable rules.

## 1. Identifying a Business Decision

A **business decision** is a choice made based on one or more facts and context, leading to an outcome or action meaningful to organizational operations. Decisions may be automated by formulas, executed by staff based on experience, or require approval from an authorized person.

Distinguish three types of information that often appear side by side:

| Type | Question to Answer | Example |
|---|---|---|
| Fact | What happened or is currently true? | Order was delivered at 14:30 on May 12; order value is 8 million VND. |
| Activity | Who does what? | Staff member opens the tracking sheet and checks documents. |
| Decision | Based on what conditions is an outcome chosen? | Requests exceeding the threshold must be approved by a team lead. |

A workflow may fully describe all activities yet still miss the decision. For example, the sentence "staff transfers the case to the manager" only describes a step. The sentence "staff transfers the case to the manager when the refund amount exceeds the delegated limit" reveals the rule. The key discovery question is: **What causes the operator to choose this branch instead of another?**

A decision typically has the following components:

- **Trigger:** the event or moment requiring the decision, such as receiving a record or before issuing an invoice.
- **Inputs:** facts evaluated, such as customer type, amount, delivery date, or document status.
- **Conditions:** rules combining inputs, including mandatory conditions and exclusion conditions.
- **Outcomes:** approve, reject, compute a value, request additional info, or route to another role.
- **Authority:** individual or role permitted to decide, approve, or override outcomes.
- **Exceptions:** situations not following normal rules and the accepted handling.

Not every operation is a business rule. Coloring a cell might just improve readability; yet if red makes staff halt processing and call a manager, that color carries real business meaning in practice. Ask users and cross-check real cases before concluding.

## 2. Why Operational Artifacts Are Crucial Sources of Evidence

Operational artifacts show how work is done under real conditions. They often record things general interviews fail to surface: which fields are mandatory, which thresholds route records elsewhere, who can edit outcomes, and which cases force staff to work outside the process.

| Source | Signals to Observe | Discovery Questions |
|---|---|---|
| Spreadsheets | Formulas, manual input cells, locked cells, dropdown lists, colors, filters, helper columns, notes, duplicate versions | How is this column calculated? Who can edit the result? Why do some rows break the formula? |
| Forms | Required fields, default values, option lists, data validation, conditional questions, attachments | Why must this info be collected? If missing, is the case blocked or processed onward? |
| Manual processes | Handoffs, approvals, queues, wait times, escalations, rework, off-channel communication | What triggers this step? Who can skip it or request rework? |
| Emails, messages, notes | Repeated phrases, requests for clarification, rejection reasons, exception instructions | Is this an agreed policy or an individual's temporary workaround? |

### 2.1. Reading Spreadsheets as a Decision Trail

Do not look only at column headers and a few data rows. Inspect structure and usage:

- **Formulas:** look for `IF`, `IFS`, `AND`, `OR`, `VLOOKUP`, `XLOOKUP`, `COUNTIF`, or threshold calculations. They may express classification conditions, fee calculations, scoring, or escalation.
- **Manual input cells next to formula cells:** these may be where staff override automated outcomes. Ask why overrides are needed and who is permitted to do them.
- **Dropdown lists and data validation:** restricted choices often reflect how the organization classifies objects or standardizes decisions.
- **Conditional formatting and colors:** colors may indicate status, priority level, or warnings. Confirm color meanings with users rather than guessing.
- **Locked cells, hidden ranges, hidden sheets, and lookup tables:** these may hold thresholds, price tables, classification codes, or separately managed parameters.
- **Copies and versions:** multiple files named `final`, `final-new`, or team-specific copies may indicate rules have branched or reference data is unaligned.
- **Exception rows:** rows with comments, overwritten formulas, unusual values, or manually edited statuses often contain more insight than normal rows.

A formula shows what the spreadsheet calculates at the moment of inspection; it does not prove it is official policy. Formulas can be outdated, built for one small team, or edited by staff during special cases. Always verify formulas against real records and the business owner.

### 2.2. Reading Forms to Find Conditions and Classifications

Forms determine what data is collected and sometimes where a case goes next. Pay attention to:

- Required fields often indicate minimal facts needed to make a decision.
- Selection lists may contain business categories, reasons, risk levels, or statuses recognized by the organization.
- Default values may reflect process assumptions. Check whether users usually keep or change them.
- Conditional questions and form sections appearing based on previous answers may encode processing branches.
- Validation rules may block incomplete cases from advancing, or may merely be technical conveniences.
- Attachment, signature, or confirmation fields may be mandatory evidence for a type of decision.

In particular, ask why a field exists. If the answer is "for extra info," that is not enough. Determine whether that info is used for calculation, classification, proving eligibility, authorization, or dispute resolution.

### 2.3. Observing Manual Processes Instead of Only Reading Manuals

Written procedures usually describe the standard path. Actual work also involves queues, waiting for replies, verbal exchanges, reminders, rework, and exceptions. Follow a record from start to finish, recording:

1. Who receives the record and which info do they check first?
2. At which step does the record advance, pause, get rejected, or transfer to someone else?
3. What rules, tools, or experience does the handler rely on to choose a branch?
4. When data is missing or the system lacks support, what do they do?
5. Where is the outcome recorded, and who is regarded as the authoritative source?

If staff must ask a senior colleague whenever encountering a certain type of record, undocumented business knowledge may exist. If a team uses a side sheet to "fix" data before entering it into the system, investigate what decision is happening in that fixing step.

## 3. A Repeatable Discovery Workflow

Effective discovery starts from real records and a clear business question. There is no need to read every spreadsheet in the organization immediately. Pick one high-impact decision, trace it across roles and tools, and expand as evidence builds.

```mermaid
flowchart TD
    A[Pick a decision to understand] --> B[Trace a real case]
    B --> C[Collect related spreadsheets, forms, and workflows]
    C --> D[Compare standard cases and exceptions]
    D --> E[Write candidate rules and record evidence]
    E --> F[Verify with authorized owner]
    F --> G[Standardize terminology and update model]
    F -->|Not yet agreed| E
```

### Step 1: Choose a Decision Question

Phrase the question as a choice the business must make, for example:

- Is the record eligible for approval?
- Does the transaction need manager approval or automatic processing?
- Which price tier or policy applies to the order?
- Which cases must be routed to a specialized department?
- When is a request considered overdue?

Prioritize decisions impacting customers, revenue, cost, risk, compliance, or processing time. Define time scope, user groups, and record types to avoid mixing different policies.

### Step 2: Trace a Record End-to-End

Ask an operator to open a specific record and narrate what they did. Ideally, watch their actions directly across spreadsheets, forms, and tools. Record timestamps, available facts, participants, outcomes, and rationale for choosing outcomes.

Do not ask only "what is the standard process?". Ask "for this record, what did you decide at this step, based on what information?". Scenario-anchored questions help participants recall actual conditions instead of reciting an idealized process.

### Step 3: Compare Multiple Case Types

One happy-path case rarely suffices to deduce a rule. Find at least these case groups if they exist:

- Normal cases processed smoothly per workflow.
- Cases rejected or halted.
- Cases needing additional data or approval.
- Cases granted an exception or having outcomes overridden.
- Cases with missing, conflicting, or late data.

Comparing cases reveals which facts actually change the decision. If two nearly identical records yield different outcomes, look for differences in timing, role, evidence, policy version, or context that the spreadsheet does not show.

### Step 4: Ask Questions to Clarify Rules

The following questions often uncover hidden parts of the business:

- What conditions are mandatory to pick this outcome? Are there exclusion conditions?
- Are thresholds measured in calendar days or business days? Which event starts the clock?
- If an input is missing, is the decision deferred, rejected, or given a default value?
- Who has authority to approve or override? Is a reason or evidence required?
- Does the rule differ by customer type, product, channel, region, or time?
- When two data sources conflict, which takes precedence and who resolves it?
- Does this rule have an effective date, expiration date, or version?
- What happens after the decision is made? Who must be notified and what data must be updated?

Also ask "when was the last time this rule was misapplied or needed an exception handling?". A concrete story clarifies rule limits faster than a general answer.

### Step 5: Record Evidence, Interpretations, and Hypotheses Separately

Do not merge everything heard into "confirmed rules." Distinguish:

- **Observed evidence:** formula in a cell, form option, staff action, processed record.
- **Interpretation:** possible meaning of evidence, e.g., yellow appears to mean record pending.
- **Candidate rule:** testable statement, e.g., "records exceeding threshold A require team lead approval."
- **Confirmed rule:** rule verified by an authorized business owner against real cases.

Record the confirming party, confirmation date, applicability scope, and open questions. If two groups describe things differently, preserve both interpretations and investigate why: they may belong to two policies, two stages, or two different bounded contexts.

### Step 6: Verify Using Concrete Examples

Bring candidate rules back to domain experts as a table of conditions and outcomes. Ask them to check both standard and exception cases. If possible, pick a historical record and ask: "According to the rule just described, what should the outcome be? Did the actual outcome match? If not, why?"

A rule is clear enough only when business people and developers can predict the same outcome for the same set of facts while knowing who has authority to handle exceptions.

## 4. End-to-End Example: Discovering a Refund Decision

The following example is a hypothetical scenario illustrating the method. The 7-day and 30-day milestones are example data only, not general policy or legal advice.

A customer care team uses a spreadsheet named "Refund Request Tracking." It has columns `MaYeuCau`, `LoaiHang`, `SoNgayTuKhiNhan`, `DaMo`, `KetQuaDeXuat`, `NguoiDuyet`, and `GhiChu`. The proposed outcome column uses the formula:

```excel
=IF([@LoaiHang]="TheQuaTang","TuChoi",IF(AND([@SoNgayTuKhiNhan]<=7,[@DaMo]="Khong"),"TuDong",IF([@SoNgayTuKhiNhan]<=30,"CanQuanLyDuyet","TuChoi")))
```

Reading the formula, we can form initial hypotheses:

1. Gift cards (`TheQuaTang`) are rejected (`TuChoi`).
2. Regular goods (`HangThuong`) requested within 7 days and unopened (`Khong`) can be processed automatically (`TuDong`).
3. Requests within 30 days that fail auto-approval conditions require manager approval (`CanQuanLyDuyet`).
4. Requests beyond 30 days are rejected by the proposed outcome.

Next, inspect several records:

| Record | Observed Facts | Outcome in Sheet | Actual Notes |
|---|---|---|---|
| R-101 | Regular goods, 4 days, unopened | Auto (`TuDong`) | Processed automatically. |
| R-102 | Regular goods, 12 days, opened | Manager approval (`CanQuanLyDuyet`) | Manager checked and approved. |
| R-103 | Regular goods, 38 days | Reject (`TuChoi`) | Staff escalated to manager because item was defective; manager approved exception after reviewing evidence. |
| R-104 | Gift card, 2 days, unopened | Reject (`TuChoi`) | Rejected by item category. |

Record R-103 reveals the formula does not express the whole business behavior. There is an exception branch involving defective items and manager authority. Simply copying the formula into new software could reject a case the organization currently permits as an exception.

From here, the discovery team needs to ask further:

- Is "defective item" determined by customer description, inspection result, or confirmed defect code?
- What evidence is required before a manager approves an exception?
- Which managers may approve? Are there amount limits or extra approval tiers?
- Are the 7-day and 30-day marks counted from purchase date, delivery date, or customer receipt confirmation date?
- Are gift cards excluded in every scenario, even when a defect occurs?
- When a manager overrides the outcome, does the sheet record approver, timestamp, and reason?

After verification, the team can document a candidate decision table like below. This table still requires domain expert confirmation before becoming official policy:

| Item Type | Days Since Receipt | Condition | Candidate Outcome | Authority |
|---|---:|---|---|---|
| Gift card | Any | Any | Reject per example policy | Staff applies rule |
| Regular goods | Up to 7 | Unopened, no defect recorded | Propose auto-approve | Per automated authority |
| Regular goods | Up to 30 | Fails auto conditions | Escalate for manager approval | Manager |
| Regular goods | Over 30 | No confirmed exception | Propose reject | Per example policy |
| Regular goods | Over 30 | Verified defect | Exception review | Authorized manager |

This example shows three complementary sources: formulas expose standard conditions, forms show required facts, and records plus manual steps reveal approval authority and exceptions. No single source alone fully describes the decision.

## 5. Documenting Decisions into Verifiable Artifacts

After each discovery session, create a brief record for each decision. The template below suffices for business and technical teams to review together:

```yaml
decision_id: REFUND_ELIGIBILITY
business_question: "Is the refund request eligible for processing?"
trigger: "When receiving a refund request"
inputs:
  - "Item type"
  - "Receipt date and request submission date"
  - "Item condition"
  - "Defect evidence (if any)"
candidate_rule: "Apply standard conditions; exception cases require review by an authorized person"
outcomes:
  - "Auto-approve"
  - "Escalate for manager approval"
  - "Reject"
  - "Request additional evidence"
owner: "Role accountable for refund policy"
evidence:
  - "Spreadsheet name, sheet, and relevant formula cell"
  - "Historical record IDs cross-checked"
exceptions:
  - "Defective items reviewed outside standard window"
confidence: "Needs confirmation with policy owner"
open_questions:
  - "Which event starts the timeline clock?"
effective_from: "Undetermined"
```

When recording evidence, specify document name, sheet, column or cell, file version, record ID, and confirming role. This helps others trace findings back and spot when source documents change.

A good decision record must answer four questions: where the rule came from, who confirmed it, which cases it applies to, and what remains unclear. Do not record a hypothesis as an official rule merely because it appears in a formula or was mentioned by one individual.

## 6. Translating Findings into Domain Language and Model

Once decisions are verified, express them in language used by domain experts and understood consistently across the team. For instance, if the organization distinguishes "request received," "request eligible," "request approved," and "exception granted," do not merge all of them into one vague status like `Valid`.

### 6.1. Building a Glossary of Terms

For each key term, record definition, examples, usage conditions, and easily confused words. Helpful questions include:

- Is "receipt date" the date the carrier reports successful delivery or the date the customer confirms?
- Does "opened item" refer to outer packaging, seal, or product usage?
- Does "approved" mean a decision was made or money was successfully refunded?
- Is "exception" a case permitted by policy or a case needing a special decision request?

Small differences in wording can lead to big differences in data models and system behavior.

### 6.2. Identifying Rules, Constraints, and Responsibilities

Classify findings so developers know which parts need modeling:

- **Eligibility rules:** determine whether an object is allowed to proceed.
- **Calculation rules:** compute fees, limits, points, deadlines, or amounts.
- **Routing rules:** decide which processing group or role owns a record.
- **Consistency invariants:** conditions that must always hold, e.g., cannot refund more than the paid amount.
- **Decision authority:** specifies who can approve, reject, or override.
- **Time-based rules:** specify effective dates, deadlines, data cutoff timestamps, or policy versions.

A single rule might be enforced in multiple places in the current state. When designing the model, identify where responsibility for that rule lives and how other parts consume the result, avoiding letting each screen or service interpret a policy on its own.

### 6.3. Connecting to DDD Concepts

Decision discovery provides inputs for strategic and tactical design, yet avoid assigning DDD concepts prematurely before sufficient evidence exists.

- **Subdomain:** groups of decisions can reveal a distinct business capability, such as refund management or credit management. Consider business goals and value of that capability, not just a spreadsheet's filename.
- **Bounded context:** if the same term is understood differently across teams, or one team has its own policies and model, that may signal a context boundary to investigate. Differences must be verified by responsibilities and model usage.
- **Entity:** an object with identity and lifecycle, such as `YeuCauHoanTien` (RefundRequest), may be needed if a record is tracked across multiple states and decisions.
- **Value object:** concepts like `KhoangThoiGianHoanTien`, `SoTienHoan`, or `LyDoHoanTien` can be represented as immutable values with clear rules.
- **Aggregate:** decisions on state and consistency can indicate which group of data must change as one unit. For example, approval status and decision details may need protection together.
- **Domain service:** a business evaluation may fit a domain service if it does not belong naturally to a specific entity or value object. Keep rules close to the domain model rather than turning them into generic technical utilities.
- **Repository:** if the business needs to retrieve requests by ID or domain criteria, repositories provide access to domain objects without coupling business rules to storage mechanisms.
- **Domain event:** events such as `YeuCauHoanTienDuocTiepNhan`, `YeuCauHoanTienCanQuanLyDuyet`, `YeuCauHoanTienDuocChapThuan`, or `NgoaiLeHoanTienDuocChapThuan` can express what happened after a decision. Event names should reflect domain language and confirmed occurrences.

Not every decision requires its own class, service, or event. Choose structures based on complexity, lifecycle, consistency boundaries, and communication needs across parts of the system.

## 7. Common Mistakes

**Treating formulas as official policy.** Formulas only reflect part of how a tool currently works. Check versions, overridden cells, and exception cases, then confirm with the policy owner.

**Interviewing only managers.** Managers may understand goals and policies, while frontline staff know bottlenecks and real-world handling. Cross-check both perspectives.

**Observing only the happy path.** Records rejected, awaiting info, escalated, or overridden often expose critical conditions. Do not treat exceptions as noisy data to ignore.

**Inferring from colors or column names.** A `Priority` column does not explain how priority is calculated; a red cell does not prove a violation. Ask for meaning, conditions, and real consequences.

**Ignoring override rights.** If staff can edit outcomes without saving reasons, new software risks losing an existing decision mechanism. Clarify who can override, under what conditions, and what audit trail is needed.

**Mixing rules across teams or eras.** Teams may share names while applying different policies; rules also change by effective date. Clearly record scope and timing instead of creating an inaccurate generic rule.

**Modeling too early.** Do not turn every Excel column into an entity attribute or every manual step into a service. First understand decisions, terms, responsibilities, and business boundaries.

**Not identifying rule owners.** When nobody knows who has authority to confirm, developers easily end up deciding policy themselves. Clearly record the responsible person or role and put unresolved questions on a clarification list.

## 8. Required Outputs After a Discovery Iteration

A complete discovery iteration should produce concise, traceable, and business-confirmed artifacts:

1. **Source inventory:** spreadsheets, forms, workflows, versions, and roles in use.
2. **Actual flow diagram:** steps, roles, handoffs, wait points, and where decisions are made.
3. **Decision catalog:** business questions, inputs, conditions, outcomes, authority, and exceptions.
4. **Decision tables:** condition-outcome combinations verified with examples.
5. **Glossary:** agreed definitions for concepts prone to differing interpretations.
6. **Evidence and open questions log:** observed sources, confirming owners, confidence levels, and issues to resolve.
7. **Model implications:** rules, constraints, lifecycles, and boundaries to examine further in DDD design.

Before wrapping up, check:

- [ ] Traced at least one real record from start to finish.
- [ ] Examined normal cases and important exceptions.
- [ ] Identified which facts change the decision outcome.
- [ ] Clarified roles authorized to approve or override.
- [ ] Distinguished observed evidence from hypotheses and confirmed rules.
- [ ] Verified terminology and examples with domain experts.
- [ ] Documented applicability scope, effective dates, and open questions.

Discovering hidden decisions bridges daily operations and the domain model. When developers understand why a record is approved, rejected, escalated, or handled as an exception, they have the foundation to name concepts accurately, assign responsibilities, and design consistent rules. Spreadsheets, forms, and manual workflows thus become evidence used alongside domain experts to build a model reflecting how the organization actually makes decisions.
