# Returning to the TDD Cycle After Exploration Instead of Keeping Experimental Code

When requirements still have many unclear points, a development team sometimes needs to write a short snippet of code to try a library, inspect a data format, measure an API's behavior, or compare a few technical options. This activity is commonly called a *spike* or technical exploration. A spike's goal is to reduce unknowns and help the team make a decision. That goal differs from building long-term maintainable production code.

Risk arises when exploratory code gradually becomes the official implementation. Spike code is usually written quickly, handles only sample data, skips error handling, lacks thorough tests, and may contain unverified assumptions. If kept as-is and patched with extra branches to meet a delivery deadline, the team carries forward temporary choices without knowing whether they match requirements.

In Test-Driven Development (TDD), the safe transition is to use the spike to learn, document what was learned, define a behavioral contract, and then return to the **Red–Green–Refactor** cycle. Write tests from confirmed examples, watch them fail for missing behavior, implement minimally to pass, and refactor under the protection of test evidence. Exploratory code can be discarded completely; what must be retained are the knowledge, test data, and verified decisions.

## What Does a Spike Solve?

A spike is a small-scoped, usually time-boxed exploration task aimed at answering a technical question or clarifying an uncertain area. For example:

- Can the current CSV library read UTF-8 files with a BOM and CRLF line endings?
- What status code and JSON structure does a vendor API return on invalid data?
- Can a query handle the expected data volume within the time budget?
- Do two storage options support transactions or locking as required?
- Is a library compatible with the project's JDK and framework versions?
- What edge cases exist in real input data that are absent from documentation?

A spike should answer a clearly articulable question. "Explore the whole data import system" is too broad; "confirm whether the parser preserves trailing empty fields on a CSV line" is a concrete question.

A successful spike does not necessarily produce production code. Its outcome may be concluding that a library meets needs, discovering a limitation, ruling out an option, or identifying a business question needing confirmation. Its value lies in what the team learned and what evidence guides the next decision.

## Distinguishing Spikes, Prototypes, and Production Implementation

These terms are often used interchangeably, yet their goals and completion criteria differ.

| Work Type | Goal | Completion Criteria | How Code Is Handled |
|---|---|---|---|
| Technical spike | Answer an unclear question, reduce risk. | Has conclusion, evidence, and remaining assumptions. | Usually discarded; retain only reviewed and verified parts if justified. |
| Prototype | Demonstrate a flow or experience to gather feedback. | Stakeholders can evaluate the idea or usage. | Can be discarded or rewritten after feedback. |
| Proof of concept (PoC) | Prove a technical capability is achievable. | Evidence exists for a specific capability or integration. | Not automatically production-grade. |
| Production implementation | Deliver committed, operable behavior. | Meets requirements with tests, error handling, security, and maintainability. | Maintained, reviewed, and evolved under project processes. |

A prototype may look complete yet lack access control, malformed-input handling, concurrent load handling, observability, or error recovery. A PoC may prove a library connects to a service without proving the system operates safely when the service times out.

Do not judge code by whether it "worked once". Judge it against the purpose it was created to serve.

## Designing a Spike with Clear Exit Criteria

Before writing exploratory code, define:

1. **Question to answer:** what is unknown and which decision depends on it?
2. **Scope:** which component or flow needs exploration, and what falls outside the question?
3. **Evidence to collect:** sample data, responses, benchmarks, logs, experiment results, or library documentation?
4. **Time limit:** when to stop and summarize findings or request further decisions?
5. **Exit criteria:** what evidence suffices to pick an option or conclude further exploration is needed?

For example, a spike checking a CSV parser might be limited to half a day and answer only three questions: does the library support BOM, does it preserve trailing empty fields, and does it handle CRLF? The spike does not need to build an import screen, write to a database, or construct the entire order workflow.

Timeboxing prevents endless exploration. When time expires, summarize what is known and what remains unclear. If evidence is insufficient, propose a follow-up spike with a narrower question or ask the business owner to decide.

## How to Isolate Exploratory Code

Spike code should reside in a separate branch, experimental directory, or worktree so it is easy to identify and remove. Guidelines:

- Do not place spike code into production packages before deciding to adopt it.
- Do not connect to production environments or use real credentials to test an idea.
- Never let a spike write irreversible data to real databases, queues, or services.
- Use synthetic data or sanitized copies.
- Document the entry point and how to run it so others can reproduce results.
- Keep necessary logs and samples, but never secrets, personal data, or unneeded artifacts.
- Mark the code as experimental if it must remain temporarily for others to inspect.

If the spike modifies configuration or creates resources, document cleanup steps. An experiment using network ports, temp folders, containers, or sandbox accounts must include resource teardown even when the experiment fails.

## Record What Was Learned, Not Just the Code Snippet

After exploration, write a brief note so others understand why the team chose the next direction. You can use this structure:

| Item | Content to Record |
|---|---|
| Question | What the spike was tasked to answer. |
| Method | Library version, configuration, data, and commands tried. |
| Observations | Actual results, logs, or reproducible examples. |
| Conclusion | To what extent the question was answered. |
| Decision | Option selected or discarded, and why. |
| Assumptions | What is assumed but not yet verified. |
| Remaining risks | Untested scenarios or unverified dependencies. |
| Next steps | Behavior to specify, tests to write, or follow-up questions to ask. |

Distinguish **observations**, **assumptions**, and **decisions**. For example: "the library returns an empty string for the trailing field" is an observation if reproduced; "every partner file uses this format" is an assumption if only one file was tested; "the system must reject an empty quantity field" is a business decision once confirmed by the owner.

Do not turn a single observation into a universal requirement. If sample data is not representative, clearly state the limits of the evidence.

## Turning Findings into a Behavioral Contract

Before returning to TDD, translate exploration findings into a description of behavior observable by callers or users. A sufficiently clear contract usually answers:

- What shape and value domain do valid inputs have?
- How are invalid inputs handled?
- What structure and meaning does the return value have?
- Which boundary cases must be supported?
- What side effects exist and when do they occur?
- When one step fails, is data partially written?
- Which limits belong to requirements, and which are merely technical choices?

If a spike uncovers a library quirk, do not assume that quirk is the product contract. For example, a parser might silently ignore an extra CSV field. The team still needs to decide whether the application should accept, warn on, or reject that row.

When the contract is unclear, ask the rule owner or record the open question. Never use accidental prototype output as a test's expected value.

## End-to-End Example: Exploring CSV Order Line Import

Suppose an application needs to import order lines from a CSV file exported by another system. Initially, docs say only that the file contains SKU and quantity. The team does not yet know whether real files have a BOM, which line endings are used, how empty fields are represented, or whether duplicate SKUs are allowed.

### Spike: Discovering the Real Format

An exploratory snippet can read a few sample files and print how lines and fields split:

```java
import java.util.Arrays;

final class CsvSpike {
    static void inspect(String sample) {
        for (String line : sample.split("\\R", -1)) {
            System.out.println(Arrays.toString(line.split(",", -1)));
        }
    }
}
```

This snippet's sole goal is quick data inspection. It is not a production parser: it validates no header, handles no quoting, checks no SKU format, classifies no errors, and does not guard against partial results.

After trying sample files, the team notes:

- Some files start with a UTF-8 BOM.
- Files contain both LF and CRLF.
- Blank lines appear at the end of files.
- A row with an empty quantity field produces an empty string as the last element when using `split(",", -1)`.
- Some SKUs appear twice.

These observations do not automatically decide what the product should do. After consulting the business owner, the team agrees on the contract for version one:

1. Files use UTF-8 with an exact header `sku,quantity`; a leading BOM is accepted.
2. LF or CRLF is accepted; blank lines are ignored.
3. Both fields are trimmed of leading/trailing whitespace.
4. SKUs must consist of uppercase letters A–Z, digits, or hyphens; non-empty.
5. Quantity must be a positive integer.
6. Duplicate SKUs within the same file are errors; do not auto-sum.
7. If any row is invalid, the entire import is rejected and no partial list is returned.
8. This CSV format version does not support quoted fields or commas inside values; if requirements change, the team will adopt a full CSV library.

The crucial point is that the contract is confirmed after exploration. The spike only surfaced the situations needing decisions.

## Back to Red: Writing Tests from Confirmed Examples

Once the contract is clear, create examples with independent expected values. Example with Java 17 and JUnit 5:

```java
record OrderLine(String sku, int quantity) {}

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderCsvImporterTest {
    private final OrderCsvImporter importer = new OrderCsvImporter();

    @Test
    void importsValidRowsAndIgnoresBlankLines() {
        String csv = "sku,quantity\nSKU-1,2\n\nSKU-2,1\n";

        assertEquals(
                List.of(new OrderLine("SKU-1", 2), new OrderLine("SKU-2", 1)),
                importer.importCsv(csv)
        );
    }

    @Test
    void acceptsUtf8BomAndCrLf() {
        String csv = "\uFEFFsku,quantity\r\nSKU-1,2\r\n";

        assertEquals(
                List.of(new OrderLine("SKU-1", 2)),
                importer.importCsv(csv)
        );
    }

    @Test
    void trimsFieldsBeforeCreatingOrderLine() {
        String csv = "sku,quantity\n SKU-1 , 2 \n";

        assertEquals(
                List.of(new OrderLine("SKU-1", 2)),
                importer.importCsv(csv)
        );
    }

    @Test
    void rejectsEmptyQuantity() {
        String csv = "sku,quantity\nSKU-1,\n";

        assertThrows(ImportFormatException.class, () -> importer.importCsv(csv));
    }

    @Test
    void rejectsDuplicateSku() {
        String csv = "sku,quantity\nSKU-1,1\nSKU-1,2\n";

        assertThrows(ImportFormatException.class, () -> importer.importCsv(csv));
    }

    @Test
    void rejectsNonPositiveQuantity() {
        String csv = "sku,quantity\nSKU-1,0\n";

        assertThrows(ImportFormatException.class, () -> importer.importCsv(csv));
    }
}
```

These examples serve as oracles for the agreed behavior. Before implementation exists, tests calling `importCsv` fail because the class or behavior does not yet exist. That is a meaningful Red if tests are discovered and fail due to assertions or missing expected behavior, not JUnit misconfiguration.

Not every observation from the spike needs to become a production test. Keep only cases belonging to the contract or errors explicitly chosen to be handled. If the spike uncovered a rare file format that the product does not support, document it as a limitation rather than turning it into a test expecting acceptance.

## Green: Writing Minimal Implementation Per the Contract

Once tests are Red for the right reason, write just enough code to satisfy the contract. The example illustrates a parser for the stated CSV subset; if the product requires quoting, escaping, and commas inside fields, use a CSV library rather than extending a hand-rolled parser.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

final class ImportFormatException extends RuntimeException {
    ImportFormatException(String message) {
        super(message);
    }
}

final class OrderCsvImporter {
    List<OrderLine> importCsv(String content) {
        if (content == null || content.isEmpty()) {
            throw new ImportFormatException("CSV content is required");
        }

        String normalized = content.startsWith("\uFEFF")
                ? content.substring(1)
                : content;
        String[] lines = normalized.split("\\R", -1);

        if (lines.length == 0 || !"sku,quantity".equals(lines[0].trim())) {
            throw new ImportFormatException("Unexpected CSV header");
        }

        List<OrderLine> result = new ArrayList<>();
        Set<String> seenSkus = new HashSet<>();

        for (int index = 1; index < lines.length; index++) {
            String line = lines[index].trim();
            if (line.isEmpty()) {
                continue;
            }

            String[] fields = line.split(",", -1);
            if (fields.length != 2) {
                throw new ImportFormatException("Invalid field count at row " + (index + 1));
            }

            String sku = fields[0].trim();
            String quantityText = fields[1].trim();
            if (!sku.matches("[A-Z0-9-]+")) {
                throw new ImportFormatException("Invalid SKU at row " + (index + 1));
            }

            int quantity;
            try {
                quantity = Integer.parseInt(quantityText);
            } catch (NumberFormatException error) {
                throw new ImportFormatException("Invalid quantity at row " + (index + 1));
            }
            if (quantity <= 0) {
                throw new ImportFormatException("Quantity must be positive at row " + (index + 1));
            }
            if (!seenSkus.add(sku)) {
                throw new ImportFormatException("Duplicate SKU at row " + (index + 1));
            }

            result.add(new OrderLine(sku, quantity));
        }

        return List.copyOf(result);
    }
}
```

The result list is returned only after the entire file has been validated. If any row fails, the method throws an exception and callers never receive a partial list. This is all-or-nothing behavior within the example scope. If the business requires importing valid rows while reporting errors individually for bad rows, the contract and result type must be designed differently.

Rerun the tests. Once they pass, Green is achieved for the current examples. Continue adding confirmed cases such as invalid headers, empty SKUs, non-integer quantities, extra fields on a row, and header-only files.

## Refactoring After Behavior Is Protected

Once tests pass, improve structure in small steps. For the example parser, you could:

- Extract `parseLine` to process one row.
- Extract `parseQuantity` to parse and check range constraints.
- Use a structured error result with codes and line numbers instead of plain string messages.
- Move SKU rules into a separate validator if multiple use cases share it.
- Replace the manual parser with a CSV library if the contract expands to support quoted fields.
- Separate file reading from content parsing so unit tests do not need the filesystem.

After each structural change, rerun existing tests while keeping expected values unchanged. If you want to change behavior—for instance, deciding duplicate SKUs should accumulate rather than fail—write or update tests per a separate business decision before editing the implementation. Do not call behavior changes refactoring.

## Should Spike Code Be Kept, Rewritten, or Discarded?

There is no rule that every line of exploratory code must be deleted immediately, yet it should never be assumed production-ready by default. Decide based on evidence:

| Situation | How to Handle |
|---|---|
| Code only prints data or tests an API once. | Discard after saving needed results and conclusions. |
| Code contains unverified assumptions. | Do not ship to production; convert assumptions into questions or tests once decided. |
| An algorithm proved suitable and reusable. | Consider porting only the needed small portion, write independent specification tests, review, and refactor before use. |
| A library or adapter was selected after the spike. | Build a production adapter per the contract with request/response and error tests; do not copy the test harness verbatim. |
| The spike produced valuable fixtures. | Sanitize data, strip sensitive info, and turn into test fixtures with clear expected results. |
| Exploration results are outdated after requirement changes. | Discard or mark obsolete; do not retain as canonical docs. |

If you decide to reuse a snippet, treat it as brand-new code entering production: review every branch, define the contract, write tests, verify error handling and security, review dependencies, and remove exploration-only code. "It ran in the spike" does not replace these steps.

## Do Not Mechanically Copy Spike Tests into Production Tests

Tests in a spike might only verify that a library returns some value on a sample. That helps answer a technical question, yet may not reflect product behavior.

For example, a spike might check:

```java
assertEquals(2, parser.parse(sample).size());
```

This test does not specify which two rows must exist, which fields are required, or how bad rows are handled. When transitioning to TDD, write tests from the business contract:

```java
assertEquals(
        List.of(new OrderLine("SKU-1", 2), new OrderLine("SKU-2", 1)),
        importer.importCsv(csv)
);
```

Expected results must be verified independently. Simply copying spike output as the expected value can legitimize bugs present in the exploratory snippet itself.

## Handling Unclear Requirements Discovered During a Spike

Sometimes technical exploration exposes a business question nobody noticed earlier. For example:

- If a file has duplicate SKUs, accumulate them or report an error?
- If one row is malformed, reject the whole file or import the remaining rows?
- If a partner returns HTTP 202, wait for completion or return a processing status?
- If an operation times out after the server received the request, is retrying allowed?
- If two updates arrive concurrently, which version is considered valid?

These issues cannot be resolved solely by picking a library. Present sample inputs and possible outcomes, ask the business owner to confirm, and only then write tests. If no decision exists yet, keep the question on the open-issues list and avoid baking an assumption into the implementation.

## When a Spike Has Gone Too Far and Become Production Code

Occasionally a team discovers exploratory code was already merged or is serving users. Do not pretend its historical footprint can simply be erased. Bring it under controlled process:

1. Identify public boundaries and behaviors users currently rely on.
2. Gather sanitized real-world examples and confirm them with the product owner.
3. Write characterization tests to document current behavior at boundaries needing protection.
4. Separate behavior to preserve from bugs to fix and unverified assumptions.
5. Add tests for the desired required behavior before fixing bugs.
6. Refactor in small pieces, running tests after every step.
7. If the contract must change, plan compatibility and notify consumers appropriately.

Characterization tests document what the system currently does; they do not prove that behavior is right. If current behavior violates requirements, write a new test describing the right outcome and handle it as a behavior change.

## Complete Workflow from Exploration to TDD

1. **Identify the unknown.** Write a concrete question affecting a technical or business decision.
2. **Timebox the spike.** Bound scope, duration, data, and test environment.
3. **Collect evidence.** Save inputs, outputs, tool versions, configs, and reproducible results.
4. **Synthesize findings.** Separate observations, assumptions, decisions, and remaining risks.
5. **Lock down the behavioral contract.** Confirm inputs, outputs, errors, side effects, and edge cases with the right owner.
6. **Discard or isolate spike code.** Keep notes and sanitized fixtures; never promote experimental code to production by default.
7. **Write example-based tests.** Cover normal, boundary, invalid, and overlapping scenarios per the contract.
8. **Confirm Red.** Run tests and verify they fail because behavior is missing or wrong.
9. **Implement minimally for Green.** Write code matching the contract without importing out-of-scope assumptions.
10. **Refactor.** Improve structure while tests guard behavior.
11. **Expand evidence.** Add property, integration, contract, or performance tests if risk demands.
12. **Close the spike.** Record final conclusions, link tests and decisions, clean up resources, and close the experimental branch/folder.

```mermaid
flowchart TD
    A[Discover unknown] --> B[Timebox spike]
    B --> C[Experiment and gather evidence]
    C --> D[Synthesize observations, assumptions, and risks]
    D --> E{Behavioral contract clear?}
    E -->|No| F[Clarify with owner or run narrower exploration]
    F --> D
    E -->|Yes| G[Discard or isolate spike code]
    G --> H[Write example-based tests]
    H --> I[Red: confirm failure for right reason]
    I --> J[Green: minimal implementation]
    J --> K[Refactor and rerun tests]
    K --> L[Add needed boundary tests]
    L --> M[Close spike and save decision]
```

## Common Mistakes

- **Keeping spike code just because it works:** code may lack validation, error handling, security, and tests. Reuse only after reviewing it as production code.
- **Spikes without a concrete question:** exploration sprawls with no clear stopping point. Define a single question and exit criteria.
- **No time limit:** the spike turns into prolonged implementation with no contract. Timebox and summarize findings on schedule.
- **Treating library behavior as product requirements:** a library might accept data the business wants rejected. Lock down the contract independently.
- **Using spike output as expected values:** bugs in the prototype become the standard. Expected values must be verified from requirements or an independent source.
- **Ignoring assumptions:** treating a single sample file as representative of all cases. Document tested domains and evidence limits.
- **Keeping tests that only check "does not throw":** tests do not verify business results. Write explicit assertions matching the contract.
- **Adding features directly onto a prototype:** temporary structure grows harder to control. Return to Red–Green–Refactor with protective tests.
- **Mixing requirement clarification with refactoring:** changing structure and behavior simultaneously complicates diagnosis. Separate decisions from implementation steps.
- **Not cleaning up spike resources:** containers, accounts, queues, or test data linger and affect other environments. Maintain a cleanup checklist.
- **Not recording conclusions:** others repeat the exploration or misunderstand why an option was chosen. Save results and link them to tests/contracts.

## Checklist for Transitioning from Spike to TDD

- [ ] The spike has a clear question, scope, and time limit.
- [ ] Evidence is reproducible, including sample data, tool versions, and relevant config.
- [ ] Observations, assumptions, decisions, and risks are recorded separately.
- [ ] Product behavior has been confirmed with the appropriate owner.
- [ ] Valid inputs, invalid inputs, edge cases, and side effects are defined.
- [ ] Test expected values come from an independent contract, not blindly copied spike output.
- [ ] Exploratory code has been discarded, isolated, or reviewed prior to reuse.
- [ ] New tests fail due to missing or incorrect behavior, not setup/discovery issues.
- [ ] Implementation is written minimally to reach Green.
- [ ] Refactoring preserves expected outcomes and behavioral semantics.
- [ ] Integration or other tests cover boundaries that unit tests do not reach.
- [ ] Experimental resources, credentials, and temporary data have been cleaned up.
- [ ] Spike conclusions and technical decisions are saved so others do not repeat the exploration.

Technical exploration helps teams learn rapidly when requirements or technologies are unclear, yet exploratory code does not automatically become production code. Preserve the evidence and knowledge, turn conclusions into a behavioral contract, and start fresh with Red tests that have clear expected outcomes. Once the implementation reaches Green and is refactored under test protection, the team turns lessons learned from the spike into software that can be understood, tested, and maintained long term.
