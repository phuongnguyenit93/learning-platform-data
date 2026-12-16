# Distinguishing Behavior to Preserve from Defects to Fix via Separate Decisions

An invoicing system has been running for years. While refactoring the tax calculation function, the team discovers that the current system rounds tax **per line item**, then sums the lines. A new implementation computes tax on the entire invoice subtotal before rounding. For most invoices both approaches yield the same result, yet for certain small amounts they differ. Should the team preserve the old result because "refactoring must preserve behavior", or change the result because the new implementation looks simpler?

That question cannot be answered merely by reading the code. The old result is **observed behavior**; it could be a committed contract, an intentional business choice, a long-standing defect, or an unspecified rule nobody has decided yet. **Characterization tests** record what the system currently does. They do not automatically prove that behavior is right.

This distinction is central to refactoring: **behavior to preserve** must rest on contracts and authoritative decisions; **defects to fix** must be confirmed as separate behavior changes. Mixing the two makes it hard to tell whether a regression came from structural refactoring or a business logic change, and risks accidentally turning a bug into a new contract.

This lesson belongs to the **Testing and Diagnosis** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, surface risks in responsibility and maintainability, verify them using context, tests, and metrics, and then choose suitable refactorings rather than making mechanical edits. This lesson focuses on **distinguishing behavior to preserve from defects to fix via separate decisions**, especially when legacy code has been running for a long time and existing tests do not fully reflect the contract.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **observed behavior**, **expected behavior**, and **approved contract**.
2. Explain that characterization tests capture current behavior without approving it by default.
3. Gather evidence from business requirements, API contracts, data, change history, users, and incidents.
4. Classify a behavior as **keep, confirmed defect, unresolved, or obsolete**.
5. Separate behavior-preserving refactoring from behavior-changing bugfixes.
6. Write tests for both legacy paths and newly approved outcomes, including edge cases and side effects.
7. Write decision records, migration plans, and evidence so reviewers know why a behavior was kept or changed.

## 1. Three Concepts That Must Not Be Equated

### 1.1. Observed Behavior

**Observed behavior** is what the program actually does in a concrete scenario. It can be observed via:

- Return values and persisted data.
- HTTP status codes, response bodies, and emitted events.
- Result ordering, defaults, error messages, or exceptions.
- Side effects such as sending emails, charging money, creating records, or writing audit logs.
- Execution timing, retries, timeouts, and concurrency.

Observing behavior does not mean the behavior was intentionally designed.

### 1.2. Expected Behavior

**Expected behavior** is the outcome required by an authoritative source in a defined context. Sources may include:

- Approved product requirements or domain policies.
- Published API/event contracts.
- Confirmed business, financial, or operational rules.
- Product/domain owner decisions.
- Compatibility commitments to consumers or historical data.

An opinion in a code review or an implementation that "looks reasonable" is not enough to establish expected behavior.

### 1.3. Approved Contract

An **approved contract** is the set of behaviors the system is responsible for maintaining for consumers and users within a defined scope. A contract may cover:

- Valid inputs and validation.
- Outputs, ordering, precision, and rounding.
- Side effects and post-operation state.
- Error semantics, retries, and idempotency.
- Effective dates, versioning, and compatibility.

A contract may include long-standing legacy behavior, or it may be amended via an explicit decision. It is not an immutable snapshot of everything the code currently does.

### 1.4. Comparison Table

| Concept | Question | Typical evidence |
| --- | --- | --- |
| Observed behavior | What does the code currently do? | Characterization tests, traces, production data |
| Expected behavior | What should happen in this situation? | Requirements, policies, owner decisions |
| Approved contract | What has the system committed to consumers? | API specs, compatibility promises, contract tests |
| Defect | Which behavior fails to meet the expected/approved contract? | Reproduction, impact, decision to fix |
| Refactoring | Can structure change while preserving the contract? | Behavior-preserving tests and review |

## 2. What Do Characterization Tests Capture?

A **characterization test** (also called a behavior-capture test in some workflows) is a test written to describe **the current behavior of an unclear system or module**. It is especially useful when:

- Legacy code lacks documentation.
- A large function has many branches and side effects.
- It is unclear which details callers rely on.
- Preparing to swap implementations while preserving compatibility.
- Creating a baseline before splitting classes or moving logic.

Example:

~~~typescript
it("captures current tax rounding for two small lines", () => {
  const invoice = {
    lines: [
      { amountVnd: 5 },
      { amountVnd: 5 }
    ],
    rateBps: 1000
  };

  expect(calculateLegacyTax(invoice)).toBe(2);
});
~~~

This test states that the current implementation returns **2 VND** for this specific input. It does not state:

- Whether this is an approved financial rule;
- Whether this value is published on invoices/APIs;
- Whether this was an intentional rounding choice or a copy-paste bug;
- Whether any consumer depends on this result.

Therefore, a characterization test is **evidence of current state**, not a license to preserve every legacy behavior.

### 2.1. Different Test Types Serve Different Purposes

| Test | Goal | What it proves |
| --- | --- | --- |
| Characterization test | Record what the system currently does | Baseline of the implementation at test time |
| Contract/acceptance test | Confirm what the system must do | Approved behavior within test scope |
| Regression test | Prevent a known bug from returning | A specific behavior once the expected result is established |
| Differential test | Compare two implementations | Which inputs produce differences between two versions |
| Property-based test | Check invariants across many inputs | Properties stated in the predicate |
| Golden-master test | Compare large/hard-to-describe outputs | Output unchanged relative to selected baseline |

A test may start as a characterization test and later be promoted to a regression/contract test **once an owner confirms the behavior must be kept**. Label its purpose clearly so readers do not misunderstand.

## 3. End-to-End Scenario: Per-Line or Per-Invoice Tax Rounding?

Suppose an illustrative system uses:

- Currency: integer VND.
- Tax rate: 10% (1,000 basis points).
- Rounding rule in legacy implementation: half-up to integer VND.
- Subtotal: sum of line amounts before tax.

This is an **illustrative specification for this lesson**, not a statement of real-world tax or accounting regulations. Real projects must confirm rules with finance/domain owners and applicable legal requirements.

### 3.1. Legacy Implementation: Per-Line Rounding

~~~typescript
type InvoiceLine = Readonly<{
  lineId: string;
  netAmountVnd: number;
}>;

function roundHalfUpNonNegative(numerator: bigint, denominator: bigint): bigint {
  return (numerator + denominator / 2n) / denominator;
}

function calculateTaxPerLine(
  lines: readonly InvoiceLine[],
  rateBps: number
): number {
  const tax = lines.reduce((sum, line) => {
    const lineTax = roundHalfUpNonNegative(
      BigInt(line.netAmountVnd) * BigInt(rateBps),
      10_000n
    );
    return sum + lineTax;
  }, 0n);
  if (tax > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error("Tax exceeds safe integer range");
  }
  return Number(tax);
}
~~~

With two lines of 5 VND each:

- Tax per line: `5 × 10% = 0.5`, rounded half-up to 1 VND.
- Total tax: `1 + 1 = 2` VND.

### 3.2. Alternative Implementation: Rounding on Invoice Subtotal

~~~typescript
function calculateTaxPerInvoice(
  lines: readonly InvoiceLine[],
  rateBps: number
): number {
  const subtotal = lines.reduce(
    (sum, line) => sum + BigInt(line.netAmountVnd),
    0n
  );
  const tax = roundHalfUpNonNegative(
    subtotal * BigInt(rateBps),
    10_000n
  );
  if (tax > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error("Tax exceeds safe integer range");
  }
  return Number(tax);
}
~~~

With the same two lines:

- Subtotal: `5 + 5 = 10` VND.
- Total tax: `10 × 10% = 1` VND.

### 3.3. Differing Implementations Do Not Tell Which One Is Right

| Calculation | Line 1 tax | Line 2 tax | Total tax |
| --- | ---: | ---: | ---: |
| Per-line rounding | 1 | 1 | 2 VND |
| Invoice-total rounding | — | — | 1 VND |

A 1 VND difference in a tiny example can grow on invoices with many lines. Yet the right choice depends on the **financial contract**, how line taxes and invoice totals are stored, reconciliation rules, and legal requirements. Never choose the new calculation merely because it takes fewer lines of code.

## 4. Classify Behavior Before Deciding

When encountering a suspicious behavior, place it into one of four categories:

| Category | Meaning | Action |
| --- | --- | --- |
| **Keep** | Current behavior is a confirmed contract or business decision | Write protective tests and preserve during refactoring |
| **Confirmed defect** | Current behavior violates expected/approved contract | Separate a bugfix, test expected output, and fix deliberately |
| **Unresolved** | Observed, yet lacks owner/spec/evidence to decide | Keep unchanged during refactoring, log blockers/questions, do not guess |
| **Obsolete** | Behavior was once needed but has no valid contract/consumers left | Deprecate/migrate, then remove according to plan |

There should be no category for "looks weird so fix it". A strange behavior is an **investigation lead**, not a decision.

### 4.1. Keep Does Not Mean Never Change

A behavior preserved today can be changed tomorrow if:

- The owner approves a new contract.
- Consumers are notified and given a migration window.
- Historical data is handled appropriately.
- Old tests are replaced with tests for the new contract.
- Release/versioning and rollback are planned.

What matters is that **decisions to change behavior remain separate and justified**, rather than mixed into a refactor intended solely to change structure.

### 4.2. Confirmed Defects Should Not Be Frozen by Characterization Tests

If per-line rounding is confirmed to be a bug, do not add a permanent test asserting the old `2` VND result and call it regression protection. You can keep the characterization note in an investigation branch or decision record, yet the standard test after the bugfix must verify the approved `1` VND result.

## 5. Gathering Evidence: Do Not Decide from Code Alone

A behavior may be relied on in many places without documentation. Before classifying, inspect these sources:

1. **Requirements/domain policies**: business descriptions, financial rules, states, and boundary conditions.
2. **Public contracts**: APIs, event schemas, SDKs, file exports, and compatibility promises.
3. **Consumer behavior**: do callers depend on the output, error, or side effect?
4. **Production evidence**: logs, traces, persisted data, incidents, support tickets, and usage frequency.
5. **Change history**: when did the behavior appear, was the change intentional, are there related issues/ADRs?
6. **Domain owners**: people authorized to decide semantics and accept impact.
7. **Existing tests**: are tests verifying contracts or merely mirroring the implementation?

### 5.1. Strength of Evidence

| Evidence | Relative strength | Limitations |
| --- | --- | --- |
| Owner-approved requirement | Strong for expected behavior | May be outdated or miss new cases |
| Published API/event contract | Strong for consumer compatibility | May not describe internal rules |
| Production data and traces | Strong for observed behavior | Does not say whether behavior is right |
| Incident with root cause and decision | Strong for confirmed defect | Must check scope and versions |
| PR/commit history | Useful for finding original intent | Code may have been added as a workaround |
| Legacy unit tests | Useful for baseline | Tests may merely repeat implementation |
| Source comments | Hints | May be stale or wrong |
| Personal opinion | Investigation lead | Not a contract |

A single source is rarely enough. For instance, an API contract might state that invoice totals are integer VND without specifying per-line or per-invoice rounding. In that case, a domain/finance decision is needed.

### 5.2. Distinguishing "Long-Used" from "Committed"

A behavior can persist for years because:

- Consumers came to rely on it and it became an implicit contract.
- Nobody ever noticed the behavior was wrong.
- Legacy data forces the system to keep the old read format.
- A bug was never triggered by the specific inputs encountered.
- A temporary workaround was added and never removed.

Code age is a **signal of change risk**, not proof of correctness.

## 6. Decision Process: Keep or Fix Behavior

### Step 1 — Describe a Reproducible Case

Record inputs, preconditions, version, environment, outputs, and side effects. Avoid vague descriptions like "sometimes totals are wrong".

### Step 2 — Capture Observed Behavior

Write a characterization test or small reproduction. Name the test so it clearly states it is an **observed baseline**, not yet an approved contract.

### Step 3 — Find Expected Behavior

Read requirements/contracts and consult owners where gaps remain. Do not infer intent solely from current code or a new implementation.

### Step 4 — Compare and Classify

- Matches contract: keep.
- Differs from contract, owner confirms: defect.
- Insufficient evidence: unresolved.
- No consumers/contract remaining: possibly obsolete.

### Step 5 — Record the Decision and Scope

State clearly which behaviors are kept, which are fixed, which versions are affected, which data needs migration, and who approved it.

### Step 6 — Separate Refactoring and Bugfixes

Refactoring preserves approved behaviors. Bugfixes change behavior via separate decisions, with new tests and appropriate release notes.

### Step 7 — Verify Consumers and Data

Run unit, contract, integration, migration, and compatibility tests according to scope. Check side effects, audits, idempotency, and historical data.

~~~mermaid
flowchart TD
  A["Strange behavior discovered"] --> B["Reproduce and record observed behavior"]
  B --> C["Find expected/approved contract"]
  C --> D{"Decision with sufficient evidence?"}
  D -->|Not yet| E["Keep unchanged in refactor, log questions"]
  D -->|Yes| F{"Does current behavior match contract?"}
  F -->|Yes| G["Mark keep, add protective tests"]
  F -->|No| H["Confirm defect, create separate bugfix"]
  G --> I["Behavior-preserving refactor"]
  H --> J["Fix behavior per new contract"]
  E --> I
  I --> K["Run tests and verify consumers"]
  J --> K
~~~

## 7. Behavior-Preserving Refactoring: Keep Results, Change Structure

Suppose the finance owner confirms **per-line tax rounding** is the current contract and must be kept during this refactor. The team can extract the calculation from the service without changing the algorithm.

### 7.1. Extracting a Pure Tax Policy

~~~typescript
type TaxRateBps = number;

interface LineTaxCalculator {
  calculateLineTax(
    line: InvoiceLine,
    rateBps: TaxRateBps
  ): number;
}

class PerLineHalfUpTaxCalculator implements LineTaxCalculator {
  calculateLineTax(
    line: InvoiceLine,
    rateBps: TaxRateBps
  ): number {
    const tax = roundHalfUpNonNegative(
      BigInt(line.netAmountVnd) * BigInt(rateBps),
      10_000n
    );
    if (tax > BigInt(Number.MAX_SAFE_INTEGER)) {
      throw new Error("Tax exceeds safe integer range");
    }
    return Number(tax);
  }
}

function calculateInvoiceTax(
  lines: readonly InvoiceLine[],
  rateBps: TaxRateBps,
  calculator: LineTaxCalculator
): number {
  return lines.reduce(
    (sum, line) => sum + calculator.calculateLineTax(line, rateBps),
    0
  );
}
~~~

The refactor extracted the **per-line tax calculation responsibility** from the invoice workflow. It preserves the same formula, rounding, and aggregation. In production code, however, you must also validate rates, amounts, safe integer bounds on the sum, and currency per contract. The snippet focuses on structure and does not replace full validation.

### 7.2. Characterization Test Before Refactoring

~~~typescript
describe("legacy invoice tax behavior", () => {
  it("rounds tax per line before summing", () => {
    const lines = [
      { lineId: "a", netAmountVnd: 5 },
      { lineId: "b", netAmountVnd: 5 }
    ];
    expect(calculateTaxPerLine(lines, 1000)).toBe(2);
  });
});
~~~

Once the owner confirms this behavior must be kept, rename it to a more specific contract test:

~~~typescript
it("keeps the approved per-line half-up tax rule", () => {
  const lines = [
    { lineId: "a", netAmountVnd: 5 },
    { lineId: "b", netAmountVnd: 5 }
  ];
  const calculator = new PerLineHalfUpTaxCalculator();
  expect(
    calculateInvoiceTax(lines, 1000, calculator)
  ).toBe(2);
});
~~~

The test name and decision record explain **why the 2 VND result is protected**. Before confirmation, keep the first test labeled as characterization and log the question; do not rename it to pretend it is an approved contract.

### 7.3. Before/After Comparison

With a representative input set:

~~~typescript
for (const sample of invoiceSamples) {
  expect(newCalculator(sample)).toEqual(oldCalculator(sample));
}
~~~

This is a useful **differential test** when refactoring complex implementations. It proves equivalence on the selected samples, not that the samples cover all inputs or that legacy logic is business-correct. Combine it with contract tests and property tests.

## 8. Intentional Bugfix: Changing Behavior via a Separate Decision

Suppose after investigation, the finance owner confirms the right contract must be **rounding on the invoice total**, making the old per-line result a defect. Then:

1. Document the defect and affected scope.
2. Record the approved expected result.
3. Write a new test requiring `1` VND for two 5 VND lines.
4. Update the tax calculation policy.
5. Determine whether historical invoices stay unchanged or require adjustment via a separate workflow.
6. Update release notes, reconciliation, and monitoring.

### 8.1. Bugfix Test Against Expected Behavior

~~~typescript
it("rounds tax once on the approved invoice subtotal", () => {
  const lines = [
    { lineId: "a", netAmountVnd: 5 },
    { lineId: "b", netAmountVnd: 5 }
  ];
  expect(calculateTaxPerInvoice(lines, 1000)).toBe(1);
});
~~~

This test should not run alongside a contract test still demanding `2` VND for the same input and version. If two contracts must coexist during a migration period, distinguish **policy versions deliberately** rather than letting conflicting expected results sit without context.

### 8.2. Do Not Silently Alter Historical Data

If issued invoices store tax amounts, changing tax calculation code should not cause those invoices to change when re-read. Make a separate decision on:

- Should old invoices remain untouched?
- Are credit notes or adjustments required?
- Must data be backfilled?
- Who approves and audits the change?
- Do historical reports read stored snapshots or recalculate?

**Fixing logic for new transactions** does not grant permission to alter historical records.

## 9. When Unclear: Keep Unchanged During Refactoring and Log Questions

Some behaviors lack documented requirements:

- An API returns HTTP 200 with an error body.
- A list is sorted in an undocumented order.
- A job sends duplicate notifications on retry.
- The system accepts timezone-less timestamps.
- A missing field defaults to an empty string.

Do not automatically treat all of them as bugs, nor freeze them as contracts. Instead:

1. Reproduce and record observed behavior.
2. Find consumers and real impact.
3. Identify the owner authorized to decide.
4. Record questions, assumptions, and risks.
5. Avoid changing behavior during structural refactoring.
6. If forced to change for urgent safety reasons, document the approver and rollback plan.

An "unresolved" item can block a business change, yet it does not necessarily block refactoring a part **independent of that decision**.

## 10. Naming and Organizing Tests to Avoid Turning Bugs into Contracts

### 10.1. Distinguish Tests by Purpose

| Name/Label | Use when | Keep long-term? |
| --- | --- | --- |
| `characterization` | Capturing unconfirmed legacy behavior | Temporary; must be reviewed |
| `approved-contract` | Owner confirmed behavior must be kept | Yes |
| `known-defect` | Reproducing a confirmed bug | Can convert to regression test targeting expected result |
| `migration-baseline` | Capturing pre-migration output/version | For the migration duration |
| `compatibility` | Protecting legacy consumers during support window | For the support window |

You do not need these exact tags in your test framework. Use equivalent test names, folders, or metadata. What matters is that **reviewers know what the test protects**.

### 10.2. Avoid Overly Broad Assertions

A golden-master snapshot of an entire JSON payload can lock every field, including timestamps, unstable orderings, or non-contract internal fields. When the snapshot changes, reviewers cannot tell which part is meaningful behavior.

Prefer to:

- Assert fields and side effects meaningful to consumers.
- Normalize unstable data if outside the contract.
- Split snapshots by parts with distinct semantics.
- Record which version/policy a fixture belongs to.
- Use schema/contract tests for public payloads.

### 10.3. Do Not Weaken Tests Just to Pass Refactoring

If an old test fails after refactoring, do not delete assertions or loosen tolerances just to turn the pipeline green. Classify it:

- Refactoring regression.
- Old behavior was a confirmed defect.
- Old test depended on non-contract implementation details.
- Flaky test or unrepresentative fixture.

Each case requires a separate decision with recorded reasoning.

## 11. Verifying Across Multiple Test Layers

Decisions to keep or fix behavior need evidence tailored to scope:

| Test layer | Verifies | Example |
| --- | --- | --- |
| Unit | Algorithms and edge cases | Rounding, validation, status transitions |
| Characterization | Current behavior | Legacy output before refactoring |
| Contract | Commitments to consumers | Invoice responses, event schemas |
| Integration | Collaborating components | DB snapshots, transactions, outbox |
| End-to-end | Observable user behavior | Preview does not issue; issue creates invoice |
| Migration | Old data converts properly | Backfilling policy versions |
| Differential | Two implementations agree on samples | Legacy calculator vs extracted calculator |
| Property-based | Invariants across many inputs | Non-negative tax, `total = subtotal + tax` |

### 11.1. Property Test Examples

For tax calculation contracts:

~~~typescript
it("invoice total equals subtotal plus approved tax", () => {
  const result = calculateInvoice(sampleLines, approvedTaxPolicy);
  expect(result.totalVnd).toBe(
    result.subtotalVnd + result.taxVnd
  );
});

it("tax is non-negative for non-negative taxable amounts", () => {
  const result = calculateInvoice(sampleLines, approvedTaxPolicy);
  expect(result.taxVnd).toBeGreaterThanOrEqual(0);
});
~~~

These two tests illustrate simple properties; property-based frameworks can generate many input sets to verify them. Never write overly broad properties like "every invoice has 10% tax" if contracts allow exempt, zero-rated, or multi-jurisdiction items.

### 11.2. Testing Side Effects

For an invoice issuance use case, tests must verify:

- The invoice is saved exactly once.
- The outbox event is written in the same transaction.
- Retrying with the same idempotency key does not create a new invoice.
- Email failure does not lose a committed invoice.
- Audit actor/reason is persisted if required by contract.

A test comparing only total amounts is insufficient to protect issuance behavior.

## 12. Commonly Misunderstood Behavior Categories

### 12.1. Ordering

An API returns a list with no ordering guarantee. If refactoring changes incidental insertion order to lexical order, UI or consumers can be affected. Clarify whether ordering is a contract; if not, tests should avoid depending on uncommitted order.

### 12.2. Default Values

Missing fields defaulting to `0`, `null`, or a specific value can be compatibility behavior. Defaults can also hide missing data. Confirm consumers and migrations before changing them.

### 12.3. Error Semantics

Changing HTTP 404 to 200 with an error body is a contract change even if the handler code becomes "cleaner". Likewise, turning exceptions into `null` can prevent callers from distinguishing not-found from system errors.

### 12.4. Retries and Idempotency

A retried job may emit duplicate events. If consumers deduplicate by event ID, that is critical behavior. Never delete idempotency keys during refactoring simply because the code looks simpler without them.

### 12.5. Time and Timezones

Timestamps interpreted in server timezone may have produced historical data. Switching to UTC can be the right improvement, yet requires checking contracts, migrations, and boundary dates. Never silently shift outcomes for all records.

### 12.6. Case Sensitivity and Normalization

Emails, usernames, product codes, and external IDs may be compared case-insensitively in some places. Broader normalization can merge distinct identities. Decide based on domain semantics and real data.

### 12.7. Side Effects

A legacy method sending email before saving to the DB may be a bug, or consumers may rely on that order. Changing order requires reviewing transactions, retries, event delivery, and duplicates.

## 13. Decision Record: Explicitly Document Keep or Fix

A short decision record avoids repeating the same debates:

~~~text
Behavior:
- Tax is rounded per invoice line.

Observed:
- Two 5 VND lines at 10% rate yield 2 VND total tax.
- Characterization test reproduces consistently on current version.

Expected/approved contract:
- Unconfirmed / or finance owner confirms per-line half-up.

Evidence:
- Requirement/ADR:
- API/invoice contract:
- Consumer:
- Production data/incident:

Decision:
- KEEP / FIX / UNRESOLVED / DEPRECATE

Scope:
- Refactor:
- Bugfix:
- Data migration:
- Compatibility:

Approval:
- Owner:
- Date:
- Version/effective date:

Tests:
- Characterization:
- Contract:
- Regression:
- Integration:

Risks and rollback:
- ...
~~~

If the decision is **UNRESOLVED**, never record the expected contract as if it were approved. Record who needs to confirm and by when an answer is needed.

### 13.1. Example of a Confirmed Keep Decision

~~~text
Decision: KEEP
Behavior: Per-line half-up tax rounding
Reason: Finance contract v3 specifies tax per invoice line.
Refactor scope: Extract calculator; preserve rate, rounding and aggregation.
Bugfix scope: None in this change.
Tests: Characterization baseline converted to approved contract test.
Historical data: Unchanged.
Owner: Billing domain + Finance.
~~~

### 13.2. Example of a Confirmed Bug Decision

~~~text
Decision: FIX
Behavior: Per-line rounding differs from approved invoice-level rounding.
Reason: Finance contract v4 requires rounding on invoice subtotal.
Refactor scope: Already completed separately with old behavior preserved.
Bugfix scope: Change tax aggregation for new invoices.
Tests: Expected result for edge values, contract and integration tests.
Historical data: Keep issued invoice snapshots; adjustment is separate workflow.
Owner: Finance + Billing domain.
~~~

These two records represent **two mutually exclusive decisions for two different conclusions**; they must not be applied simultaneously to the same policy version.

## 14. Separating Refactoring and Bugfixes in the Workflow

### 14.1. A Structural Change

Goal: improve responsibility and readability while keeping approved behavior.

- Capture baseline.
- Add missing contract tests.
- Extract functions/classes/modules.
- Migrate callers.
- Compare outputs and side effects.
- Do not change expected values unless the test itself is confirmed wrong.

### 14.2. A Bugfix

Goal: fix behavior that violates the contract.

- Record reproduction and impact.
- Confirm expected result.
- Write regression test for expected behavior.
- Fix logic.
- Handle existing data and compatibility.
- Write release notes and monitor post-deploy.

### 14.3. Should There Be Two PRs?

Splitting into two PRs usually eases review:

1. **Refactor PR**: behavior unchanged, tests confirm equivalence.
2. **Bugfix PR**: behavior changed per decision record.

Two PRs are not mandatory in every case. If both changes are tightly coupled or must ship together, a single PR can work, provided **commits, sections, tests, and decisions remain separate** so reviewers can tell which part is refactoring and which part is a behavior change.

## 15. Migration and Compatibility When Legacy Behavior Is a Contract

If legacy behavior is relied on by consumers:

- Maintain the old API/version for the support window.
- Introduce the new API/version with confirmed semantics.
- Measure which consumers still rely on legacy behavior.
- Migrate data and consumers in stages.
- Deprecate only after confirmation.

If legacy behavior was a bug yet data was already persisted under the old rule:

- Do not automatically recompute all historical data.
- Record version/provenance when possible.
- Separate new transactions from historical records.
- Use adjustment/audit workflows when correcting issued records.
- Ensure rollbacks do not reintroduce the bug or corrupt new data.

### 15.1. Policy Versioning Example

~~~typescript
type TaxRoundingPolicy =
  | Readonly<{ version: "LINE_HALF_UP_V1"; scope: "PER_LINE" }>
  | Readonly<{ version: "INVOICE_HALF_UP_V2"; scope: "PER_INVOICE" }>;

type IssuedInvoiceSnapshot = Readonly<{
  invoiceId: string;
  subtotalVnd: number;
  taxVnd: number;
  roundingPolicyVersion: TaxRoundingPolicy["version"];
}>;
~~~

This illustrates **recording explicit policy versions** if the system genuinely must support two semantics. Do not version every internal function; version only behaviors that are contracts or affect finalized persisted data.

## 16. Connection to Code Smells and Diagnosis

| Code smell | Why easily confused with behavior to keep | How to verify |
| --- | --- | --- |
| **Long Method** | Old branches mix workarounds and real business rules | Extract piece by piece, test behavior, and confirm owner |
| **Large Class** | Class has many responsibilities yet callers depend on legacy API | Find change reasons, contracts, and dependencies |
| **Duplicate Code** | Two similar formulas differ in semantics/rounding | Compare inputs, outputs, owners, and policy versions |
| **Feature Envy** | A method reads many fields on another object yet may be a contract adapter | Identify who owns the decision |
| **Shotgun Surgery** | One rule changes in many places yet may reflect legitimate boundaries | Classify each touchpoint by reason |
| **Inconsistent Interfaces** | One API returns different shapes depending on legacy mode | Cross-check contracts per mode |
| **Global Data** | A shared config value may have become a compatibility contract | Check scope, version, and consumers |

A refactor can both **clarify behavior to keep** and expose bugs. Document the two findings separately; never use a code smell label as a substitute for a business decision.

## 17. Pitfalls When Deciding to Keep or Fix

### Pitfall A — "Legacy code does this, so we must keep it"

Implementation only proves observed behavior. Contracts/owners are required for confirmation.

### Pitfall B — "New code is cleaner, so legacy behavior is a bug"

Implementation simplicity does not prove right semantics. Rounding, ordering, defaults, and error semantics can be contracts.

### Pitfall C — Characterization Tests Turn Every Bug into a Standard

Adding tests for current behavior without noting intent can enshrine bugs long-term. Label them, write decisions, and review after investigation.

### Pitfall D — Deleting Old Tests Because They Break Refactoring

Failing tests may signal regressions. Classify failures before deleting or changing expected results.

### Pitfall E — Changing Expected Results Without an Owner

A code reviewer may agree technically yet lack authority to alter financial policies or API contracts. Record the approver.

### Pitfall F — Mixing Refactoring and Bugfixes Without Separating Evidence

When outputs shift, no one knows whether structure or business logic caused it. Separate commits or document test scopes clearly.

### Pitfall G — Testing Only the Happy Path

Behaviors commonly diverge at rounding boundaries, nulls, empties, duplicates, retries, timezones, and concurrency. Test boundary inputs per contract.

### Pitfall H — Ignoring External Consumers

SDKs, partners, export jobs, or scripts may rely on behavior invisible inside the repo. Check usage/contracts before making breaking changes.

### Pitfall I — Silently Mutating Historical Data

New logic must not quietly alter issued invoices, captured payments, or published events. Run separate migrations/adjustments.

### Pitfall J — Keeping Obsolete Workarounds

A workaround may have protected an old consumer whose support window ended. Verify usage and deprecation before removing.

### Pitfall K — Overly Broad Golden Masters

Large snapshots can lock non-contract fields, turning harmless changes into false regressions. Assert only meaningful parts.

### Pitfall L — Comparing Two Implementations and Concluding Both Are Right

Differential tests only prove equivalence on chosen inputs. Both implementations can share the same defect; use an independent contract oracle.

### Pitfall M — Equating Business Errors with Technical Errors

Timeouts or provider errors can be operational behavior; returning HTTP 500 vs retrying has its own contract. Never alter error handling just to shorten a method.

## 18. Practice Exercises on Behavior Classification

For each scenario, identify **observed behavior**, the expected/approved contract to seek, the category (`KEEP`/`FIX`/`UNRESOLVED`/`DEPRECATE`), the tests to write, and whether to separate refactoring from bugfix.

### Scenario A — Per-Line Tax Rounding

The current system rounds per line. A new implementation rounds on the invoice total, differing on small line amounts.

**Hint:** Capture a characterization test first. Consult the finance owner and read the invoice contract. Keep per-line only if confirmed; if invoice-level is the true policy, create a separate bugfix.

### Scenario B — API Returns List in Insertion Order

The API states no ordering guarantee, yet some clients display items in received order.

**Hint:** Observed order is not necessarily a contract. Check consumers and requirements. You may need to add a sort parameter/ordering guarantee before changing implementation.

### Scenario C — Retry Sends Email Twice

A job can send duplicates when a worker restarts. Support reported some customers received two emails.

**Hint:** Strong defect candidate; verify event/idempotency contracts, reproduction, and impact. Write regression tests for retry/duplicate handling; do not lock duplicate emails with a permanent characterization test.

### Scenario D — HTTP 200 with Validation Error

A legacy endpoint returns 200 with an `error` field; external SDKs parse it that way.

**Hint:** Likely a compatibility contract even though it breaks modern conventions. Keep during refactoring; if status codes must change, create a separate version/migration.

### Scenario E — Missing Field Defaults to 0

Some legacy records lack `discountRate`; code defaults to `0`. It is unclear whether this is an intentional default or bad migration data.

**Hint:** `UNRESOLVED` until schema/version and data history are inspected. Do not change to `null` or reject all records during refactoring before confirmation.

### Scenario F — Timezone-less Timestamp

A legacy API accepts local date-time strings and the server interprets them in the deployment timezone.

**Hint:** High risk, yet check consumers and history first. May be a confirmed bug; migrating to explicit timezones requires versioning/compatibility.

### Scenario G — Case-Insensitive Search

Users find accounts when entering uppercase emails even though stored values are lowercase.

**Hint:** May be a useful contract or undocumented behavior. Verify identity semantics, normalization, and collisions; do not switch to case-sensitive merely for simplicity.

### Scenario H — Old Invoices Change Totals After Policy Update

A presenter recalculates tax under the current policy instead of reading the snapshot.

**Hint:** If issued invoices must preserve history, this is a defect. Test saving/reading snapshots and policy versioning; never silently alter old invoices.

### Scenario I — A Legacy Flag Is Always False

All internal callers pass `includeLegacyFormat = false`; no consumer uses `true`.

**Hint:** Candidate for `DEPRECATE` after verifying usage and public contracts. Do not delete immediately if external SDKs outside the repo still use it.

### Scenario J — Two Helpers Share Code Yet Differ in Rounding

Billing rounds half-up; Analytics uses decimal averages and half-even rounding.

**Hint:** Do not merge them just because both have a `roundMoney` function. Clarify semantics/owners; duplication may be acceptable or abstracted with an explicit policy parameter.

### Scenario K — Permission Leak Only When Cache Is Stale

A user's permission is revoked, yet the cache permits access for several more minutes.

**Hint:** Verify authorization freshness/SLA and security contracts. This may be a severe defect; test cache invalidation, expiry, revocation, and concurrency.

### Scenario L — Default Locale Shifts to Browser Locale

Previously the server defaulted to `vi-VN`; after refactoring it used the browser locale and formatted money differently.

**Hint:** Check whether locale is a user preference or an API contract. If server locale was committed behavior, keep it during refactoring; changing defaults is a separate behavior change.

## 19. Reviewer Checklist Template

~~~text
Behavior under review:
- Description:
- Input/reproduction:
- Version/environment:

Observed behavior:
- Output:
- Side effects:
- Error/state:
- Evidence/test:

Expected/approved contract:
- Requirement/API/domain policy:
- Owner:
- Consumer:
- Effective version/date:

Classification:
- KEEP / FIX / UNRESOLVED / DEPRECATE
- Reason:

Refactor:
- What structure changes:
- What behavior must hold:
- Characterization/contract tests:

Separate bugfix:
- Expected result:
- Regression test:
- Data migration:
- Compatibility/rollout:

Validation:
- Unit:
- Integration:
- Contract:
- Production evidence:
- Rollback:
~~~

## 20. Application Workflow and Final Checklist

### Workflow

1. **Reproduce** the behavior with deterministic inputs and environment.
2. **Capture observed behavior** with characterization tests or traces.
3. **Locate the contract** from requirements, APIs, data, history, and owners.
4. **Classify** as `KEEP`, `FIX`, `UNRESOLVED`, or `DEPRECATE`.
5. **Write a decision record** specifying version/consumer/data scope.
6. **Protect behaviors to keep** with contract/regression tests.
7. **Refactor structure** without changing approved behaviors.
8. **Fix defects separately** with expected-result tests and migration plans.
9. **Run multi-layer tests** and verify side effects, compatibility, and historical data.
10. **Monitor after deploy** to confirm real behavior matches the decision.

### Checklist

- [ ] Did I distinguish observed behavior from expected/approved contracts?
- [ ] Do characterization tests clearly state whether they capture current behavior or are approved as contracts?
- [ ] Have I checked relevant callers, API/event contracts, and production data?
- [ ] Has an authorized owner confirmed whether the behavior should be kept or fixed?
- [ ] Has the strange behavior been classified as `KEEP`, `FIX`, `UNRESOLVED`, or `DEPRECATE`?
- [ ] Does the refactor preserve contract outputs, ordering, errors, side effects, and timing?
- [ ] Does the bugfix have an independent expected-result test?
- [ ] Did I avoid freezing an old bug into a contract via a characterization test?
- [ ] Did I avoid deleting/loosening tests just to pass refactoring?
- [ ] Are edge cases such as rounding, nulls, retries, timezones, duplicates, and concurrency tested?
- [ ] Have external consumers and compatibility windows been considered?
- [ ] Are historical data, issued invoices, and published events protected?
- [ ] Does the decision record state owner, version, scope, and rationale?
- [ ] When unresolved, did I keep behavior unchanged in refactoring and log questions instead of guessing?
- [ ] Can post-deploy results be verified against the approved contract?

**Key takeaway:** **Characterization tests tell us what the system currently does; contracts and authoritative decisions tell us what the system should do.** Never keep a behavior solely because it is old, and never change it solely because a new implementation is cleaner. Reproduce, gather evidence, classify explicitly, and record decisions. Refactoring should preserve approved behaviors; defects require a separate bugfix with expected results, tests, and migrations. When evidence is still missing, mark it unresolved and avoid silent changes. This approach surfaces code smells and improves responsibilities without accidentally breaking contracts or legitimizing bugs.
