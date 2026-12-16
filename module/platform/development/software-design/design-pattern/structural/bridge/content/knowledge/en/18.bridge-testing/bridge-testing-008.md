# Balancing Matrix Coverage with Test Execution Cost at Scale

Bridge separates two dimensions of variation: abstraction and implementation. As the number of abstraction types and concrete implementors grows, the number of combinations to consider grows as well. With `m` abstraction types and `n` implementors, full Cartesian-product testing has up to \(m \times n\) pairs. When every integration test run must start services, allocate resources, or call slow backends, testing every pair on every build can become prohibitively expensive.

The right strategy is layering tests and choosing coverage based on risk. Test abstraction rules independently of backends, verify the shared contract on each concrete implementor, and use a targeted set of integration tests to verify key pairs. When additional configuration factors exist, pairwise testing can shrink scenario counts; however, with just the two Bridge axes and a requirement to cover every abstraction–implementor pair, pairwise still requires the full Cartesian product.

## 1. Why Does the Bridge Matrix Drive Up Cost?

Suppose a reporting system has four abstraction types:

- InvoiceReport: invoice report.
- AuditReport: audit report.
- InventoryReport: inventory report.
- UsageReport: usage report.

On the implementation side, there are five renderers:

- PdfRenderer.
- HtmlRenderer.
- CsvRenderer.
- JsonRenderer.
- ArchiveRenderer.

If every renderer supports every report type, the matrix has \(4 \times 5 = 20\) pairs. When report types grow to eight and renderers grow to seven, the pair count reaches 56. Each pair may need checks for data generation, output formatting, error handling, and dedicated resources.

~~~mermaid
flowchart LR
    A[Abstraction: 4 report types] --> C[Pairing matrix]
    I[Implementor: 5 renderers] --> C
    C --> T[Up to 20 integration pairs]
    T --> R[Execution and maintenance time grow]
~~~

Having a matrix does not mean every pair must run the same heavy test suite. Each testing layer answers a different question:

| Testing Layer | Question | Scope |
|---|---|---|
| Abstraction unit tests | Are business rules and data sent to the implementor accurate? | Each abstraction, using a fake implementor |
| Implementor contract tests | Does the concrete implementor obey the shared contract? | Each concrete implementor |
| Integration tests | Does a specific abstraction collaborate properly with a specific implementor? | Pairs selected by risk |
| End-to-end tests | Does a user workflow produce accurate results in a realistic environment? | A few representative critical workflows |

This layering catches defects near their root cause while avoiding running the entire matrix at end-to-end test cost.

## 2. Distinguishing Axis Coverage from Pair Coverage

Do not simply count executed classes. With Bridge, you need to know what has actually been verified:

- **Abstraction coverage:** has every refined abstraction had its own rules unit-tested?
- **Implementor coverage:** has every concrete implementor passed contract verification?
- **Pair coverage:** which abstraction–implementor pairs have run through integration tests?
- **Risk coverage:** have high-consequence pairs been tested deeply enough?

Let A be the set of abstractions, I the set of implementors, and V the set of business-valid pairs, where \(V \subseteq A \times I\). Let S be the set of pairs executed in integration tests. Pair coverage can be computed as:

\[
Coverage_{pair} = \frac{|S \cap V|}{|V|} \times 100\%
\]

For example, if there are 20 valid pairs and integration tests covered 8 pairs, pair coverage is 40%. That figure does not mean the remaining 60% definitely contain bugs; it clearly indicates which portion of the matrix has not been run directly.

When pairs carry different risk levels, you can also calculate risk-weighted coverage:

\[
Coverage_{risk} =
\frac{\sum_{c \in S \cap V} w(c)}
{\sum_{c \in V} w(c)} \times 100\%
\]

Here w(c) is the risk weight of a pair. Weights should reflect failure impact, defect probability, code recency, and incident history; never assign numbers just to flatter metrics. Both metrics complement each other: pair coverage shows how much of the matrix ran, while risk coverage shows how well critical areas were prioritized.

## 3. Testing Each Abstraction with a Fake Implementor

The abstraction owns business rules, data construction, and delegation timing. These behaviors can be tested without running every real backend.

For instance, InvoiceReport builds ReportData and calls ReportRenderer.render(...). A fake renderer captures the received data:

~~~java
final class RecordingRenderer implements ReportRenderer {
    private ReportData received;
    private int callCount;

    @Override
    public void render(ReportData data) {
        received = data;
        callCount++;
    }

    ReportData received() {
        return received;
    }

    int callCount() {
        return callCount;
    }
}
~~~

An abstraction unit test can verify:

~~~java
@Test
void invoiceBuildsExpectedDataAndDelegatesOnce() {
    RecordingRenderer renderer = new RecordingRenderer();
    Report report = new InvoiceReport(
            renderer, "INV-42", "Nguyen An", 250_000L);

    report.export();

    assertEquals(1, renderer.callCount());
    assertEquals("Invoice INV-42", renderer.received().getTitle());
    assertTrue(renderer.received().getLines().contains("Total: 250000 VND"));
}
~~~

This is an illustrative JUnit 5 test; getter names and data types should match your project's code. The fake does not verify whether PDF or HTML is valid. It verifies the abstraction's exact responsibility: constructing accurate data and delegating properly. With ten report types, you can test each one using a fake without starting ten renderers.

Cases to prioritize for each abstraction:

- Valid inputs and boundary inputs.
- Business rules specific to that abstraction type.
- Data passed across to the implementor having all fields in a backend-neutral structure.
- Delegation counts and handling when the implementor reports errors.
- Business state after success or failure, if the abstraction manages state.

## 4. Running Contract Tests on Each Concrete Implementor

Every concrete implementor must obey the same contract. Instead of writing nearly identical suites per renderer, build a shared contract test suite runnable against each implementation.

For example, the ReportRenderer contract might require:

1. Accepting valid data and producing output with corresponding content.
2. Preserving row order without dropping or reordering rows if ordering is required by the contract.
3. Handling empty titles and bodies according to documented rules.
4. Returning clear errors when output cannot be produced.
5. Never mutating immutable input data.

With JUnit 5, you can define a base contract test class and supply the renderer via a factory:

~~~java
abstract class ReportRendererContractTest {
    protected abstract ReportRenderer createRenderer();

    @Test
    void rendersTitleAndLines() {
        ReportRenderer renderer = createRenderer();
        ReportData data = new ReportData(
                "Sample Report",
                List.of("Line A", "Line B"));

        RenderedDocument result = renderAndCapture(renderer, data);

        assertTrue(result.contains("Sample Report"));
        assertTrue(result.contains("Line A"));
        assertTrue(result.contains("Line B"));
    }

    @Test
    void rejectsNullData() {
        ReportRenderer renderer = createRenderer();

        assertThrows(IllegalArgumentException.class,
                () -> renderer.render(null));
    }

    protected abstract RenderedDocument renderAndCapture(
            ReportRenderer renderer, ReportData data);
}
~~~

Each concrete renderer provides a factory and an output-capturing helper:

~~~java
final class PdfRendererContractTest extends ReportRendererContractTest {
    @Override
    protected ReportRenderer createRenderer() {
        return new PdfRenderer(new InMemoryPdfTarget());
    }

    @Override
    protected RenderedDocument renderAndCapture(
            ReportRenderer renderer, ReportData data) {
        return ((PdfRenderer) renderer).renderForTest(data);
    }
}
~~~

This snippet is an illustrative skeleton: RenderedDocument, InMemoryPdfTarget, and renderForTest represent fixtures or test APIs supplied by the project. The same contract suite works for HTML, CSV, or JSON. When output formats differ, the contract should assert shared invariants or use an output reader/normalizer rather than comparing raw byte streams for exact equality.

Contract tests catch a non-compliant implementor before pairing it with multiple abstractions. They do not replace integration tests: two individually compliant components can still clash on a specific coordination detail.

## 5. Selecting Integration Test Pairs by Risk

Once you have unit tests for each abstraction and contract tests for each implementor, choose which pairs to run together. Never pick purely at random. A pair deserves priority if:

- It serves a high-impact business workflow, such as financial invoices or mandatory audit reports.
- The implementor was recently added, changed SDKs, changed configuration, or modified algorithms.
- The abstraction recently changed data construction, payload sizes, or encoding rules.
- Both sides have specific interaction constraints—for instance, a CSV renderer not supporting nested data types.
- That pair caused production incidents or has a history of bugs.
- It represents a critical edge path such as large payloads, Unicode, special characters, or backend failures.

Example of choosing 8 pairs from a 4 × 5 matrix:

| Pair | Selection Rationale | Priority |
|---|---|---|
| Invoice + PDF | Critical invoicing flow, verifies print layout | High |
| Invoice + CSV | Exports financial data for reconciliation | High |
| Audit + PDF | Compliance reporting requiring proper layout | High |
| Audit + Archive | Long-term archival with compression policies | High |
| Inventory + CSV | Large table export, checks delimiters | High |
| Inventory + JSON | Checks structured data output | Medium |
| Usage + HTML | Common dashboard workflow | Medium |
| Usage + PDF | Representative pair for low-churn abstraction and renderer | Low |

This is only an example of documenting rationales. In a real project, selection must reflect actual risk and known compatibility constraints. If every pair is supported and a pair was not selected, document explicitly that it currently lacks integration coverage.

## 6. Understanding Pairwise Testing Properly in a Bridge Matrix

Pairwise testing selects scenarios so that every pair of values across considered factors appears at least once. This technique shines when a system has many configuration factors, such as:

- Abstraction type.
- Concrete implementor.
- Language.
- Payload size.
- Configuration mode.
- Runtime platform.

However, note a mathematical fact: if there are only two factors—abstraction and implementor—and you require covering every pair of values between them, every pair in \(A \times I\) must appear. Pairwise cannot reduce that pair count.

Pairwise reduces scenarios when there are three or more factors. For example, instead of running every combination of 4 report types × 5 renderers × 3 locales × 2 payload sizes × 2 compression modes (240 scenarios), you can use a covering array to pick a smaller subset ensuring every pair of factor values appears. Even then, you still must add high-risk cases and business constraints that cannot be captured by pairwise coverage alone.

~~~mermaid
flowchart TD
    A[List factors and value domains] --> B[Exclude business-invalid combinations]
    B --> C[Generate pairwise scenario set]
    C --> D[Add high-risk cases]
    D --> E[Run integration tests]
    E --> F{Failures or coverage gaps?}
    F -- Yes --> G[Add targeted scenarios]
    G --> E
    F -- No --> H[Document scope and coverage limits]
~~~

Never treat pairwise coverage as proof that every interaction bug has been found. A bug might trigger only when three or four conditions coincide. For high-risk flows, add 3-way tests, specific combination tests, or full testing for that critical subset.

## 7. Handling Invalid Combinations

Not every abstraction is compatible with every implementor. For example, an ArchiveRenderer supports only finalized reports, whereas LiveDashboardReport updates continuously and cannot be exported as a static archive.

Model the valid pair set V explicitly instead of assuming all m × n pairs can run:

| Abstraction | PDF | HTML | CSV | Archive |
|---|---:|---:|---:|---:|
| Invoice | Valid | Valid | Valid | Valid |
| Audit | Valid | Valid | Valid | Valid |
| Inventory | Valid | Valid | Valid | Valid |
| LiveDashboard | Valid | Valid | Valid | Unsupported |

"Unsupported" cells must be handled explicitly. If clients are forbidden from creating that pair, factories or configuration should fail fast. If an implementor can accept requests yet lacks a capability, the contract must specify how errors are reported or how capabilities are queried. Never let tests fail due to a combination that is invalid by design.

At the same time, never mark a pair invalid just to shrink test counts. Every restriction must have a verifiable business or technical reason, backed by tests confirming the system rejects that pair properly.

## 8. Tiering the Test Suite by Speed and Goal

A pipeline can be divided into the following tiers:

| Tier | Contents | Suggested Cadence | Goal |
|---|---|---|---|
| Fast (PR) | Abstraction unit tests, lightweight contract tests, a few integration smoke tests | Every pull request | Fast feedback on rules and contracts |
| Extended (Main CI) | High-risk integration pairs, boundary data, real backends or containers | Every merge or main build | Catch high-probability coordination defects |
| Full (Nightly) | Valid-pair matrix, configuration combinations, multi-version compatibility tests | Nightly or scheduled | Broaden coverage when run cost is high |
| Pre-release | Critical end-to-end flows, fault recovery, large payloads, staging-like environment | Before release | Verify overall behavior and remaining risks |

Cadences are guidelines, not rigid rules. When a change touches a specific renderer directly, run its contract and integration tests immediately on the pull request. Running the full matrix on a schedule makes sense, yet never defer a test directly tied to the change just made.

Set time budgets for each tier and track actual execution times. When tests slow down, identify whether time goes into starting backends, generating fixtures, network calls, or waiting on retries. Use test doubles for unit tests, in-memory targets for contract tests, and reserve real services or containers for integration tests verifying real protocols or configurations.

## 9. Cutting Costs Without Losing Test Value

Several techniques can reduce runtime simultaneously:

**Reuse fixtures safely.** Use immutable sample data and shared factories to avoid rebuilding complex structures for every pair. Never share mutable state across tests if it introduces order dependencies.

**Start backends once per test group.** If a renderer needs a container or mock service, use class-level or suite-level fixtures. Each test must still keep its own isolated data and storage area so it never reads another test's output.

**Run in parallel when resources allow.** Independent pairs can run concurrently, provided you avoid port collisions, filename conflicts, shared buckets, shared data, and service rate limits.

**Use snapshots or normalized outputs.** For PDF or HTML, byte-for-byte comparisons create brittle tests due to timestamps, metadata, or attribute ordering. Verify key content, structure, and business properties; use controlled snapshots only when exact layout is required.

**Classify tests by cost.** Unit tests must not hit the network. Contract tests can use fake targets. Only integration tests require real backends or containers. Keep end-to-end tests small and focused on critical journeys.

**Never drop a test merely because it is slow.** If a pair carries high risk or caused severe bugs before, optimize how it runs, isolate fixtures, or schedule it appropriately rather than silently removing it from the matrix.

## 10. Example of Selecting a Targeted Test Set

Suppose there are three abstractions (Invoice, Audit, Inventory) and three implementors (PDF, HTML, CSV), giving nine valid pairs. The team might design:

1. Three abstraction unit test suites, each using RecordingRenderer.
2. Three contract test suites, each concrete renderer running the shared implementor rules.
3. Four integration tests covering high-risk or format-sensitive pairs.
4. One rejection test for unsupported combinations if capability constraints apply.
5. One nightly job running all nine pairs when time budgets allow.

| Item | Illustrative Groups / Scenarios | Replaces Other Layers? |
|---|---:|---|
| Abstraction unit tests | 3 | Does not replace contract or integration tests |
| Implementor contract tests | 3 | Does not prove all pairs collaborate properly |
| Integration tests in PR | 4 | Covers only the selected pairs |
| Full nightly matrix | 9 pairs | Adds direct pair coverage |

Do not collapse these counts into a single percentage because they measure different goals. Report separately: how many abstractions have unit tests, how many implementors passed the contract suite, how many valid pairs ran integration tests, and which high-risk pairs remain uncovered.

## 11. When Should You Run the Full Matrix?

Testing the full Cartesian product remains the right choice when:

- The valid pair count is small and total runtime is acceptable.
- Backend behavior varies significantly depending on abstraction type.
- High-risk or compliance-mandated pairs require direct proof.
- The implementor contract or shared data model just changed.
- A new abstraction or implementor was just added and substitutability must be verified across every valid partner.
- The system previously experienced bugs specific to a single pairing.

If running the full matrix takes little time, keeping the pipeline simple by running everything can be easier to maintain than complex test-selection logic. Optimize only when the measured cost is substantial and the selection strategy is explainable and reproducible.

## 12. Test Strategy Design Checklist

Before finalizing a test strategy for a Bridge module, confirm:

1. Every abstraction, concrete implementor, and valid pair is listed.
2. Each abstraction has unit tests with a fake implementor checking rules and delegated data.
3. Each concrete implementor runs the shared contract test suite.
4. Integration pairs are chosen based on risk, bug history, and recent changes.
5. Invalid pairs have explicit constraints and tests verifying proper rejection.
6. Pairwise is used only when there are three or more factors or suitable combinatorial dimensions; never use it to claim coverage of fewer than all pairs across the two Bridge axes.
7. PR, extended CI, nightly, and pre-release tiers have tracked runtime targets.
8. Reporting distinguishes abstraction, implementor, pair, and risk coverage.
9. Parallel tests do not share mutable resources or conflicting data.
10. Any failing pair can be re-run independently to reproduce and diagnose the bug.

Bridge multiplies possible pairings with variant counts, yet it does not force every build to run every test at the same cost. Abstraction unit tests and implementor contract tests verify each axis; integration tests verify selected pairs; scheduled or pre-release full-matrix runs fill in coverage as needed. State clearly what was tested and what remains, optimizing runtime while keeping trustworthy evidence that both sides collaborate reliably.
