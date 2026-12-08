# Recording Assumptions, Open Questions, and Model-Validating Evidence

During domain discovery, the development team often hears different descriptions of the same workflow. Domain experts explain how work works, operations staff cite exceptional cases, policy documents describe official regulations, and system data shows what actually happened. These information sources can complement one another, yet they can also conflict.

A domain model should therefore be treated as a model of understanding under continuous verification. A statement that sounds plausible in a meeting is not necessarily a business rule. A workflow described in documentation does not necessarily reflect how people operate. If developers turn unclear points into code too early, assumptions inadvertently become default system behavior.

Recording assumptions, open questions, and evidence helps both domain experts and developers see what is already understood, what remains uncertain, and why the current model took shape. This is a continuous activity in domain discovery, not a one-time formality before design starts.

## 1. Distinguishing Assumptions, Open Questions, and Evidence

These three types of information are closely connected yet cannot substitute for one another.

| Information Type | Meaning | Diagnostic Question | Example |
|---|---|---|---|
| Assumption | A temporary assertion the team relies on, without sufficient basis yet to treat as a confirmed rule | "What do we currently believe that still needs verification?" | "An order is only confirmed after stock has been reserved." |
| Open question | An unknown that needs clarification to understand the business accurately or make a decision | "What do we not know yet?" | "If only enough stock exists for part of an order, how does the business handle the order?" |
| Evidence | Information with a specific source and context, used to support, refute, or bound an assertion | "What observation or source are we relying on?" | "Across inspected transactions, the system only moved orders to confirmed after receiving a successful reservation result." |

An assumption is what is currently believed; an open question is what needs to be known; evidence is the basis for evaluating an assertion. Answering a question may produce an agreed rule, yet the answer itself must still be placed in context and tied to a confirming source.

Do not write an assumption as an approved requirement. For example, "the system must reject short-stock orders" sounds like an implementation requirement. A better phrasing is "The team assumes short-stock orders are rejected in full; need to confirm whether the business permits partial delivery." The second phrasing clearly reveals uncertainty and the required next action.

Similarly, "operations said that..." is information about who spoke, not automatically a rule applying to all cases. Record who provided the information, under what circumstances, and whether it reflects policy, personal experience, or one specific case.

## 2. Recording Principles

### Separate Observed Facts from Interpretation

Record what was observed first, then record how the team interprets it. Example:

- Observation: "In three inspected records, staff sent delivery requests only after stock reservation status succeeded."
- Interpretation: "Reservation may be a precondition for order confirmation."
- Question to verify: "Does this rule apply to all order types or only orders shipped from the central warehouse?"

Separating the three parts prevents readers from mistaking an inference for a confirmed fact. If an exception order is found later, the team can revisit the rule's scope without invalidating the earlier observation.

### Write Statements Specific Enough to Test

A useful assumption specifies subject, condition, and scope. "Customers can cancel orders" is too broad to verify. "Customers can self-cancel orders before the warehouse begins packing" is more concrete, though ordering channels, customer types, and exceptions still need clarification.

Avoid unbounded words like "usually," "fast," "valid," or "processed" when they affect rules. Ask domain experts for the observable or measurable meaning of those words.

### Record Scope and Timestamp

A rule may hold for one branch, contract type, sales channel, or policy period while failing elsewhere. Every entry needs an applicability scope and collection date. When policies change, the team can tell whether old evidence still applies or is outdated.

### Record Contradictory Evidence Too

Do not save only information supporting the current model. Exception cases, dissenting opinions, and mismatched data are often vital signals exposing rule boundaries or differences across departments. If two departments use the same term with different interpretations, that may indicate a need to clarify Ubiquitous Language or bounded context boundaries.

### Assign Ownership and Next Steps

Every assumption or open question needs an accountable tracker, a verification method, and a current status. "Pending confirmation" with no owner or next action is easily forgotten. The owner may be a discovery facilitator, a domain expert, or the person authorized to decide the rule.

## 3. Recording and Managing Assumptions

Assumptions arise when the team must keep discussions moving despite incomplete information. Writing them down helps the team verify proactively and assess consequences if wrong.

An assumption record should include:

| Field | Content to Record |
|---|---|
| Identifier | Stable ID for referencing across notes, models, and follow-up tasks |
| Assumption statement | One clear statement that can be verified or refuted |
| Scope | Process, transaction type, channel, unit, or conditions where it applies |
| Initial rationale | Why the team formed the assumption and initial information source |
| Affected model parts | Related terms, rules, states, entities, aggregates, domain events, or bounded contexts |
| Risk if wrong | Consequences for workflow, data, customers, or system design |
| Verification method | Interview, observation, record check, policy review, or appropriate experiment |
| Owner | Person tracking verification |
| Status and timestamps | Current status, date recorded, and last review date |

You can use statuses such as **Newly Recorded**, **Needs Verification**, **Confirmed in Scope**, **Refuted**, **Superseded**, and **Expired**. Status names can match your team's workflow, but clearly distinguish "confirmed" from "nobody objected." Silence is not confirmation.

When confirming an assumption, save the supporting evidence and applicable scope. For example, "confirmed for orders shipped from the central warehouse under current policy" does not mean the rule holds for store-pickup orders or future policies.

When refuting an assumption, do not erase the old trail. Record the reason, the evidence driving the change, and the updated assertion if any. This history helps developers understand why the model evolved and avoid re-introducing a false assumption later.

## 4. Recording and Resolving Open Questions

Open questions should stem from an unclear point affecting domain understanding, decisions, or the model. A good question is narrow enough for the right person to answer, while carrying enough context to avoid vague answers.

For example, instead of asking "How does delivery work?", split it into targeted questions:

- At what exact point is an order considered handed over to the carrier?
- Who has authority to change the address after the warehouse begins packing?
- When delivery fails, is the order re-attempted, returned to warehouse, or routed to exception handling?
- Which state serves as the basis for calculating delivery fees?

An open question record should include:

1. **Question and context:** what is unknown, related workflow, and why the answer is needed.
2. **Impact:** rules, terms, workflows, or design decisions that could be affected.
3. **Respondent or decision-maker:** who has direct knowledge or authority on the matter.
4. **Information to collect:** which records, data, observations, or role inputs are needed.
5. **Next action:** scheduled discussion, cases to observe, or documents to review.
6. **Resolution:** answer, related evidence, agreed decision, and review date.

Questions can be grouped by topic for coordination: business terms, rules and conditions, workflows, exceptions, decision authority, data, cross-department responsibilities, or system boundaries. If the answer depends on a governance decision, clearly identify the authorized decision-maker; developers should not decide on behalf of the enterprise.

Not every question requires immediate resolution. Prioritize by impact and when the answer is needed. Questions touching business invariants or data boundaries may need answers before designing aggregates. Questions about a minor report can be deferred if they do not affect current scope. When deferring, note the reason and conditions that reopen the question.

## 5. Gathering and Evaluating Evidence

Evidence can come from multiple sources. Each source illuminates a different facet of the business:

| Source | Helps Verify | Limitations to Note |
|---|---|---|
| Real work observation | Operation sequence, exception handling, handoffs between roles | One observed shift may not represent all shifts or branches |
| Expert and operator interviews | Purpose, understood rules, rationale behind decisions, rare cases | Memory, role viewpoint, and term usage can vary |
| Approved policies, contracts, procedures | Official regulations, published responsibilities and limits | Documents may be outdated or differ from operational reality |
| Transaction records and system data | Frequency, statuses, exceptions, and occurred sequences | Data reflects only what the system logged; logging may miss details or err |
| Logs, integration messages, and audit logs | Timestamps, events, and cross-system exchanges | Requires understanding technical semantics and log retention limits |
| Prototypes or process experiments | Feedback on a proposed handling or rule | Feedback in a test environment does not automatically prove real-world behavior |

No single source hierarchy fits every situation. Policy documents may be decisive when questions concern approved regulations; real observation may help more when studying ongoing work; transaction data can show frequency without explaining motives. Pick sources suited to the question and note their limits.

An evidence record should allow others to trace back and evaluate independently. At a minimum include:

- **Evidence ID and type:** stable reference ID; whether source is observation, interview, document, data, or experiment.
- **Provenance:** which document, system, role, or session provided the info.
- **Time and scope:** collection date, data timeframe, organizational unit, or transaction group examined.
- **Observed content:** brief excerpt or faithful summary, kept separate from team interpretation.
- **Links:** which assumptions or questions this evidence supports, challenges, or clarifies.
- **Limitations:** missing data, small sample, unapproved source, potential policy change, or single-role viewpoint.

If evidence contains customer data or sensitive info, keep only the minimum needed and follow organizational access controls and security policies. In discovery docs, controlled record reference IDs are usually better than copying personal data.

### Cross-Checking Multiple Sources

An interview statement can be a starting point, yet critical rules should be cross-checked against other sources where possible. For instance, an expert states every order reserves inventory before confirmation. The team can inspect approved procedures, observe several processing cases, and check exception transactions.

When sources conflict, do not pick the most convenient one. Check whether they refer to the same scope and timeframe. One person might describe standard policy, another might describe exception handling, while data reflects an older workflow version. If conflict remains, keep the question open and note what needs a decision.

Not seeing a case in a dataset does not prove it cannot happen. Likewise, a single exception does not automatically invalidate a general rule. Weigh sample representativeness, triggering conditions, and the business significance of the exception.

## 6. Example: Discovering Order Confirmation Rules

The following is an illustrative scenario in an online retail business. Records and statements are solely for demonstrating documentation practices, not real data from a specific company.

During discovery, the team hears: "Orders are only confirmed when the warehouse successfully reserves stock." If written immediately as a fixed rule, developers might design order states and integration flows based on an incomplete understanding.

The team initially records:

| ID | Type | Content | Initial Status |
|---|---|---|---|
| A-01 | Assumption | Orders are only confirmed after stock reservation request succeeds | Needs verification |
| Q-01 | Open question | If only part of the quantity can be reserved, does the business allow confirming and shipping a partial order? | Open |
| Q-02 | Open question | When a customer cancels an order, at what moment is reserved stock released? | Open |
| Q-03 | Open question | Does stock reservation expire, and who handles expiration? | Open |

In subsequent sessions, suppose the team collects these illustrative findings:

| ID | Illustrative Evidence | Discovery Implication |
|---|---|---|
| E-01 | Observing several transactions shows orders transition to confirmed only after warehouse returns a successful reservation | Supports A-01 within observed transactions; insufficient to conclude for all order types |
| E-02 | Approved operating procedure permits partial delivery if customer agrees | Shows the "partial shortage rejects whole order" assumption would fail; need to clarify how customer consent is recorded |
| E-03 | Logs of a transaction group show reservation requests can expire and be released | Introduces stock hold duration and expiration handling rules; need to verify applicable duration |

After cross-checking, the team can update A-01 to "Confirmed within inspected order types and workflow," while keeping Q-03 open until duration and exceptions are verified. Q-01 can be answered by the partial-delivery policy, yet still requires clarifying who logs consent and what happens if the customer declines.

These findings directly affect the model. The team may need to separate order processing state from stock reservation state, as the two processes have different lifecycles and transition conditions. Events like `InventoryReservationConfirmed`, `InventoryReservationExpired`, or `OrderPartiallyAccepted` may be concepts to discuss with domain experts. Final event names must reflect agreed domain language and meaning, not merely technical names invented by developers.

The example also shows evidence can clarify one rule while opening new questions. Discovery does not end when a status cell turns "confirmed"; the model continues to be reviewed as new transaction types, policies, or exceptions surface.

## 7. Connecting Records to Domain-Driven Design

Documentation creates value when it makes the business model more accurate and supports design decisions.

### Ubiquitous Language

Assumptions and open questions frequently expose ambiguous terms. For example, "confirm order," "reserve stock," and "successful delivery" may be understood differently across roles. Record how each role uses the term, concrete examples, and agreed definitions. When a term has multiple valid meanings across departments, do not force them into one definition if the underlying business truly differs.

### Strategic Design

Conflicts across teams can indicate each team operates its own model. Sales may treat an order as a customer commitment, whereas the warehouse treats a reservation request as an inventory capacity transaction. Recording who owns rules, data, and decisions helps the team identify subdomains, bounded contexts, and relationships in a context map.

Do not conclude two teams need two bounded contexts just because they disagreed once. Verify whether the difference is stable, reflects distinct business responsibilities, and leads to different models or rules.

### Tactical Design

Evidence about conditions and exceptions helps define business invariants, object lifecycles, and consistency boundaries. Only when a rule is clear does the team have grounds to discuss which aggregate owns it, which objects need identity to become entities, which values suit value objects, and which actions produce domain events.

For instance, if reservations can expire independently of the order lifecycle, the team should examine whether the two processes belong to separate objects or contexts. Discovery logs provide grounds for discussion; they do not automatically dictate aggregate boundaries or architecture.

## 8. Integrating Documentation into Discovery Activities

To prevent information from getting lost after workshops, the team should agree on a searchable repository linked to model docs, decisions, and implementation tasks.

**During discussions:** capture experts' phrasing before interpreting; flag right away which statements are assumptions, which are questions, and which information has a specific source. When disagreements arise, capture differing viewpoints and contexts rather than forcing consensus at any cost.

**After discussions:** the facilitator synthesizes notes, verifies phrasing with participants as needed, assigns owners, and schedules evidence gathering. Points that may affect the model or technical decisions should link to related diagrams, glossaries, event storming boards, or design docs.

**During clarification:** update statuses promptly when new evidence arrives. If evidence alters a conclusion, document what changed and which model elements need review. Do not update only a tracking sheet while leaving team diagrams, rules, or examples stale.

**During periodic reviews:** revisit overdue questions, high-risk assumptions, stale evidence, and conclusions affected by policy changes. When project scope shifts, re-evaluate whether earlier records still apply.

A simple tracker can use a table with columns `ID`, `Type`, `Content`, `Scope`, `Source/Evidence`, `Model Impact`, `Owner`, `Status`, `Next Action`, and `Review Date`. For large projects, split into separate registers for assumptions, questions, and evidence while keeping links via identifiers.

### Reusable Recording Template

```yaml
assumption:
  id: A-001
  statement: "Orders are confirmed only after inventory reservation succeeds."
  scope: "Orders shipped from central warehouse"
  rationale: "Statement from discussion with operations"
  affected_concepts:
    - "Order status"
    - "Inventory reservation"
  risk_if_wrong: "Order confirmation flow might reject cases eligible for partial shipment."
  owner: "Discovery facilitator"
  validation: "Cross-check procedures and transaction records with exceptions"
  status: "Needs verification"
  recorded_at: "YYYY-MM-DD"

open_question:
  id: Q-001
  question: "How does the business handle cases where only part of the quantity can be reserved?"
  context: "Order confirmation rules"
  decision_owner: "Domain expert responsible for orders"
  affected_rules:
    - "Order confirmation conditions"
    - "Partial delivery handling"
  next_action: "Discuss with operations and inspect real records"
  status: "Open"

evidence:
  id: E-001
  type: "Transaction observation"
  source: "Authorized transaction records inspected"
  collected_at: "YYYY-MM-DD"
  scope: "Central warehouse orders within selected timeframe"
  observation: "Record observed state transition sequence"
  supports:
    - "A-001"
  contradicts: []
  limitations: "Sample does not yet cover all order types"
```

This is a starter template, not a mandatory schema. Teams can add fields suited to their workflow, provided source, scope, status, and links between assertions and evidence remain traceable.

## 9. Common Mistakes

- **Turning assumptions into requirements:** unverified statements go straight into the backlog or code. Keep them marked as assumptions and promote to rules only after proper confirmation.
- **Writing overly broad questions:** questions that do not pinpoint affected decisions or model parts are hard to answer. Split into small questions with context and owners.
- **Saving conclusions while dropping sources:** future readers cannot tell whether conclusions came from interviews, policies, or data. Save sources and evidence limitations.
- **Treating one individual's opinion as enterprise-wide rule:** clarify role, scope of authority, and other teams that might handle things differently.
- **Ignoring exception cases:** exceptions can reveal boundary conditions, priority rules, or an alternate workflow. Record them and investigate frequency and meaning.
- **Closing a question simply because an answer exists:** answers must be checked for scope, authority, and supporting evidence. If insufficient, keep a provisional status.
- **Failing to revisit old records:** models may continue relying on expired policies. Attach timestamps and review when related changes occur.
- **Creating excessive bureaucracy:** long forms that serve no decision cause everyone to stop updating them. Keep only fields that aid understanding, verification, and traceability.

## 10. Quality Check Before Using Discovery Results

Before using a conclusion to adjust the domain model or make design decisions, the team can self-check:

- Are assumptions phrased as concrete statements with scope and verification methods?
- Do open questions pinpoint unknowns, owners, and next actions?
- Does evidence have clear provenance, timestamps, scope, and limitations?
- Has the team looked for contradictory cases or relevant exceptions?
- Has the conclusion been confirmed by an authorized business owner within the right scope?
- Are terminology and rules reflected consistently across glossary, diagrams, and model docs?
- Are remaining uncertainties preserved for ongoing tracking?

You do not have to wait for every question to be answered before continuing discovery or development. What matters is that the team knows the certainty level of each model part, understands risks if an assumption fails, and proactively returns to verify as more info arrives.

A good domain model does not only express what the team currently believes is true. It also shows why the team believes it, what still needs verification, and what evidence would change their understanding. When this information is recorded transparently and updated regularly, domain experts and developers have a shared basis to learn, debate, and converge on a model that faithfully reflects the business.
