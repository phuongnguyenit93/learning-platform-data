# Technical Exploration Experiments (Spikes) When Technology or Solutions Are Unclear

When developing a new feature, a team sometimes does not know whether a library meets requirements, whether an external API supports a needed data flow, or whether a design works within the system's performance and operational limits. If full implementation starts while these questions remain open, the team risks investing days in an unsuitable direction.

A **spike** is a scoped, time-boxed exploration activity aimed at reducing a specific technical uncertainty before deciding how to implement. The team creates a small experiment, gathers evidence, records what was learned, and makes a recommendation. A spike's outcome may be selecting a solution, ruling out an option, identifying risks that need further testing, or concluding that there is not yet enough evidence to decide.

In Test-Driven Development (TDD), a spike serves as support when the team does not yet understand the technology or does not yet know how to express requirements as tests. A spike helps explore technological capabilities and real constraints. Once clarity is reached, the team returns to designing the contract, writing tests that express the required behavior, and implementing via small Red–Green–Refactor cycles. Experimental spike code does not automatically become production code.

## 1. What Kinds of Uncertainty Does a Spike Resolve?

A spike should start from a question that lacks a reliable answer and whose answer can change a technical decision.

Examples:

- Does the CSV parsing library properly handle quotes, UTF-8 characters, and multi-line fields?
- Does the provider support an idempotency key for payment requests?
- Can the current database satisfy search queries with the required filters and sorting?
- Can an application emit events with a new schema while staying compatible with old consumers?
- Does the data serialization approach meet latency and payload size requirements?
- Can a framework integrate with the authentication or logging mechanism currently in use?
- Does an architecture allow streaming data without holding the entire dataset in memory?

Not every unknown requires a spike. If a question can be answered by reading official documentation, checking verified examples, or asking the team that owns the technology, take the lower-effort approach first. A spike fits when documentation is insufficient, the real environment may differ from docs, or behavior must be measured or observed to decide.

## 2. Distinguishing Spikes, Prototypes, Proofs of Concept, and Production Code

These activities may share certain techniques, yet their goals and exit criteria differ.

| Activity | Primary Goal | Typical Output | Ready for Production Immediately? |
|---|---|---|---|
| Spike | Reduce a specific uncertainty to support a decision. | Evidence, notes, recommendations, or remaining open questions. | Not by default. |
| Proof of Concept (PoC) | Prove an idea is feasible within a small scope. | A minimal flow demonstrating feasibility. | Only after redesign, testing, and hardening to production standards. |
| Prototype | Explore user experience, usage flow, or solution structure. | Interactive model or trial version to gather feedback. | Usually not; requires evaluation and re-implementation. |
| Production implementation | Deliver stable, secure, and operable behavior. | Source code, tests, configuration, runbooks, and monitoring. | Yes, after review and release process. |

A spike may produce a small PoC, yet not every spike requires writing code. Exploration can use documentation, sample queries, measurements, configuration trials, or a check with a vendor. Choose the smallest method sufficient to answer the question.

## 3. Writing Answerable Spike Questions

A question that is too broad, such as "Which technology should we use?", does not indicate what to check or when to stop. Narrow the question to a specific capability or risk.

Examples of poor questions:

- "Learn Kafka."
- "See if the new database is good."
- "Research ways to improve performance."
- "Check whether we should move to microservices."

Examples of better questions:

- "Can the current consumer process version 2 messages without breaking version 1 messages?"
- "Does CSV library A accurately parse fields containing commas, double quotes, and newlines in UTF-8?"
- "Does a query filtering by tenant, status, and date range meet target latency on a representative dataset?"
- "Does the payment provider return the same transaction when receiving the same idempotency key again after a timeout?"

A good question typically has four parts:

1. **Context:** which feature or boundary is being built?
2. **Uncertainty:** what does the team not yet know or has not verified?
3. **Conditions:** which environment, data, and constraints apply?
4. **Impacted decision:** which option will the answer help select, discard, or adjust?

## 4. Setting Hypotheses and Success Criteria Before Experimenting

If you simply run an experiment and look at the results, it is easy to cherry-pick evidence favoring a preferred option. Write down the hypothesis and acceptance criteria in advance.

Example of evaluating a CSV import library:

**Question:** Can the library process customer import files with large datasets and realistic formatting?

**Hypothesis:** The library can stream-read records, preserve UTF-8 field contents, and detect malformed rows without loading the entire file into memory.

**Evaluation criteria:**

- Accurately parses fields with commas inside quotes.
- Accurately parses escaped double quotes.
- Handles newlines inside quoted fields.
- Preserves Vietnamese characters.
- Reads record by record without holding the whole file in memory.
- Reports errors with row location or enough information to identify the bad line.
- Performance and memory usage stay within agreed thresholds on representative data.

Criteria must be measurable or observable. Avoid vague criteria such as "fast", "easy to use", or "stable" unless how they will be evaluated is defined.

## 5. Timeboxing So a Spike Does Not Become a Second Project

A spike needs a clear end deadline. A timebox is a limit on time dedicated to finding an answer, not a promise that every uncertainty will be resolved.

Some ways to organize it:

- Narrow question testable with a single example: a few hours.
- Library or API integration requiring a test environment: about one day.
- Evaluating multiple options with benchmarks and vendor coordination: may take a few days, but should be split into smaller questions and review checkpoints.

These are organizational suggestions, not rigid rules. Actual duration depends on risk level and environment access. If the timebox ends without enough evidence, clearly report what remains unknown and propose the next decision. Do not silently extend a spike merely because effort has already been invested.

Before starting, define:

- Owner and required participants.
- Start and end times.
- Single question or closely related group of questions.
- Permitted resources.
- Mandatory outputs.
- Early stop conditions if an option clearly fails.

## 6. Choosing the Smallest Experiment That Distinguishes Options

You do not need to build the entire application to test a library. Build a thin slice focused on the point of uncertainty.

For example, when exploring an external API, the experiment might only need to:

1. Send one sample request matching the schema.
2. Receive a successful response.
3. Try one key error response.
4. Test timeout or retry behavior if that is a risk to evaluate.
5. Record sanitized requests and responses with sensitive data removed.

If the question concerns scalability, the experiment needs data and load closer to real conditions. A single request cannot prove load capacity. If the question concerns compatibility, run both consumer and provider or at least verify the actual schema.

Avoid varying too many variables at once. If you change the library, configuration, database, and dataset in a single run, when results change it becomes hard to tell why. Hold other conditions constant so the experiment has explanatory power.

## 7. Designing Repeatable Experiments

A good spike can be rerun or verified by someone else. Record:

- Relevant runtime, framework, library, and operating system versions.
- Configuration used, excluding secrets.
- Size, structure, and source of test data.
- Execution steps and required commands.
- Number of measurements and how results are computed.
- Factors that could alter the results.
- Assumptions and limitations of the test environment.

For benchmarks, a single run is rarely enough. Include warm-up steps where runtime/JIT requires them, run multiple iterations, record medians and relevant percentiles, and observe CPU, memory, I/O, and GC if applicable. Never compare two options on different environments and conclude the difference comes from the technology.

If the production environment cannot be replicated, state that explicitly. A spike on a laptop can uncover formatting or API issues, yet cannot confirm performance in a production cluster.

## 8. Example: Evaluating a CSV Import Library

Suppose the application needs to import transaction data from partner CSV files. The team is unsure which library handles realistic formatting and expected data volume accurately.

### Spike Scope

- Compare at most two candidate libraries.
- Check only parsing, streaming, format errors, and resource cleanup.
- Use a synthetic fixture set containing realistic cases.
- Do not build UI, database persistence, or the full import workflow.
- End after one workday or once sufficient evidence exists for an initial decision.

### Test Dataset

| Case | Sample Data | What to Observe |
|---|---|---|
| Simple row | `A-01,100.00` | Reads two fields accurately. |
| Comma in field | `"Nguyen, An",100.00` | Does not mistakenly split into three fields. |
| Escaped quotes | `"He said ""yes""",100.00` | Preserves quote contents accurately. |
| Newline in field | Multi-line notes field | Does not treat newline inside quotes as end of record. |
| UTF-8 | Names with Vietnamese diacritics | No encoding corruption or lost characters. |
| Row with missing field | Only one column | Has clear error reporting or handling policy. |
| Large file | Synthetic data at expected scale | Can stream-read with appropriate memory usage. |

### Execution Steps

1. Create a small fixture and a large fixture reproducible from the same seed.
2. Write an independent test program for each library.
3. Feed the same data and encoding settings into each option.
4. Compare parsed results against pre-determined expected values.
5. Measure execution time, memory usage, and behavior on malformed rows.
6. Record library versions and required settings.
7. Conclude which library meets criteria or what requires further investigation.

This spike does not need to create a complete `CsvImportService`, domain mapping, repository, or endpoint. After choosing a library, the team will design the domain API and write TDD tests for the import service during formal implementation.

## 9. Example: Evaluating API Integration with Idempotency

Suppose a use case must call a provider to create a transaction, yet documentation is unclear on whether the provider guarantees that reusing an idempotency key returns the same transaction.

The spike can check:

1. Send a transaction-creation request with key `spike-payment-001` and a fixed payload.
2. Record the transaction ID and response.
3. Resend with the same key and same payload.
4. Confirm the provider returns the previous result or document the exact observed behavior.
5. Send the same key with a different payload to see how the provider handles conflicts.
6. Generate a new key to confirm it is treated as a new intent.
7. If possible, simulate a timeout after the provider has received the request and retry with the same key.

Safety conditions:

- Use only sandbox or test environments permitted by the provider.
- Do not use real cards, accounts, or customer data.
- Never send transaction-creation requests to production solely for exploration.
- Never log secrets, tokens, or payment details.
- Note the key retention window and the scope of the provider's guarantee.

The spike result guides how to build the payment adapter. It does not replace contract tests, integration tests, or the real system's reconciliation processes.

## 10. Using a Criteria Matrix to Compare Solutions

When multiple options exist, define criteria and weights before inspecting results to avoid gut-feeling choices.

Example evaluation of CSV import libraries:

| Criterion | Illustrative Weight | Option A | Option B | Evidence |
|---|---:|---|---|---|
| Realistic format accuracy | 30% | Pass | Partial pass | Quote/newline/UTF-8 fixture suite. |
| Streaming | 20% | Pass | Pass | Observed reading behavior and memory usage. |
| Error handling | 15% | Pass | Pass | Bad row reporting and messages. |
| Performance | 15% | Good | Average | Benchmark on identical dataset. |
| Integration and maintainability | 10% | Easy to integrate | Needs extra adapter | Tested with current runtime. |
| Licensing and support | 10% | Suitable | Needs verification | Documentation and release info. |

Weights in the table are illustrative only. The team should choose weights based on product risks and requirements. A mandatory criterion must not be offset by high scores on other criteria. For example, if a library fails to parse valid customer data accurately, high performance does not make it a viable choice.

## 11. Recording Evidence, Not Just Opinions

A conclusion like "library A seems faster" is insufficient for other team members to evaluate. Save metrics and measurement details:

- How many records and how large is the file in the dataset?
- Which runtime version ran each option?
- Was warm-up included and how many iterations ran?
- Was total duration measured or pure parsing time?
- Were I/O, network connection, or startup times included?
- How was memory measured, and did it include heap/GC?
- Which results are medians, percentiles, or maxima?
- Were any errors or outlier runs excluded, and why?

Never discard an anomalous result simply because it makes a preferred option look worse. If an outlier occurs, investigate its cause and report both the raw metrics and how they were handled.

For compatibility spikes, evidence may include sanitized requests/responses, schema validation, version logs, or a small reproducible test. For architectural spikes, evidence may include flow diagrams, transaction experiments, or an observed failure scenario.

## 12. Identifying Risks and Limitations of Results

Every spike has limits. A small experiment can prove a case is feasible, yet it cannot prove the entire system is production-ready.

Distinguish among:

- **Verified:** condition directly tested with supporting evidence.
- **Promising:** experiment succeeded, though scope remains narrow.
- **Unverified:** no adequate test or representative data yet.
- **Failed:** mandatory condition was not met within the tested scope.
- **Inconclusive:** environment, data, or tools did not permit determination.

For example, a spike that successfully calls an API once only verifies the basic flow. It does not prove the provider handles high load, handles network errors, protects data, meets SLAs, or maintains long-term compatibility. Never equate "called successfully" with "ready for deployment".

## 13. Distinguishing Negative Results from Failed Experiments

A spike can conclude that an option is unsuitable. That is still a valuable outcome if the question and experiment were properly designed.

Examples:

- Library does not support a required format: eliminate the option.
- Provider lacks idempotency for write operations: record the risk and evaluate client-side protections or choosing another provider.
- Query misses latency threshold on representative data: change indexes, data model, or storage strategy.
- API does not expose needed data: revise requirements or integration design.

Conversely, an experiment may fail due to a misconfigured environment, invalid credentials, unrepresentative data, or measurement errors. In that case, do not conclude the technology fails to meet needs. Classify the root cause and decide whether a follow-up spike is warranted.

## 14. Deciding When a Spike Lacks Sufficient Evidence

Not every timebox ends cleanly with Option A or Option B. You may need more details from a provider, a more realistic dataset, or another experiment.

When evidence is insufficient, record:

- Which questions have been answered?
- Which questions remain open?
- What evidence is missing?
- What is the risk of deciding immediately?
- Who or which environment is needed to test further?
- Estimated time and cost for the next step?
- Is there a safe interim option?

If remaining risk exceeds what the team accepts, do not force a conclusion just to close the spike. Propose a narrow follow-up spike with a new question and timebox, or choose a more conservative solution.

## 15. Organizing Spike Code So It Is Not Confused with Production Code

If a spike requires code, isolate it:

- Use a separate branch, sandbox directory, or experimental module.
- Name it and write a README stating clearly that it is a spike, the question under investigation, and the date/timebox.
- Do not commit secrets or production data to the repository.
- Do not configure automatic deployment or production connections.
- Do not add experimental dependencies to production modules before a decision is made.
- Do not allow spike code to accidentally become part of the default build/release.
- When finished, delete or archive per convention; keep necessary results and evidence.

You do not necessarily have to delete every line of spike code immediately. You can keep an experimental repository if it helps reproduce benchmarks or verify tricky behavior. However, label it clearly, prevent importing it into production, and manage its dependencies and security risks as an experimental artifact.

## 16. Never Push Spike Code Straight to Production

Spike code is written for rapid learning, not long-term maintenance. It often omits:

- Input validation and authorization.
- Comprehensive error handling and timeouts.
- Retries, idempotency, and transactions.
- Logging, metrics, tracing, and alerts.
- Resource limits and data protection.
- Environment-specific configuration.
- Regression tests, contract tests, and security checks.
- Readability, naming, and separation of responsibilities.

Once you decide to adopt the evaluated technology, re-implement it through the normal development workflow. You can reuse knowledge, fixtures, measurement data, or a small snippet after review, yet you must re-evaluate quality and verify with appropriate tests. Never treat "the spike worked" as proof that code is release-ready.

## 17. Turning Spike Results into TDD Work

After the spike, the team must convert what was learned into contracts and maintainable tests.

Example from the CSV evaluation spike:

1. Record the chosen library and formatting constraints.
2. Define a domain API such as `CsvTransactionImporter` instead of letting the domain depend directly on parser classes.
3. Write tests for required behaviors: quotes, UTF-8, bad rows, empty data, and size limits.
4. Run the tests to observe initial failure (Red).
5. Write a minimal adapter using the selected library (Green).
6. Refactor mapping, validation, and error handling.
7. Add integration tests for large files, resource cleanup, and performance where needed.
8. Keep the tests in the pipeline as part of the product contract.

A spike answers "under what conditions can the technology do this?". Product TDD answers "how must the application behave and how do we protect that behavior across changes?". These are consecutive activities with different goals.

## 18. Example of Transitioning from a Spike to Maintainable Tests

Suppose the spike showed the parser can stream-read. During product implementation, the team should not just keep tests calling the parser directly. Define the importer's contract:

```java
interface TransactionImporter {
    ImportResult importFrom(Path source);
}

record ImportResult(int importedCount, List<ImportIssue> issues) {}

record ImportIssue(int rowNumber, String code, String message) {}
```

Domain-level tests can verify valid data is imported and errors are reported per contract. Adapter tests verify the real parser handles CSV fixtures accurately. Integration tests verify file paths, read permissions, encoding, and stream closing.

Example behavioral test:

```java
@Test
void reportsInvalidRowWithoutLosingValidRows() {
    Path source = fixtureWithOneInvalidRow();

    ImportResult result = importer.importFrom(source);

    assertEquals(2, result.importedCount());
    assertEquals(1, result.issues().size());
    assertEquals(3, result.issues().getFirst().rowNumber());
}
```

This is an illustrative contract; the decision to keep importing valid rows when an error occurs must be confirmed with the business. If policy requires rejecting the entire file on any error, the expected outcome must reflect that. The spike reveals what information the parser can supply; product requirements decide how the application responds.

## 19. Documenting Technical Decisions

A spike should conclude with an easily discoverable decision. Use a brief Architecture Decision Record (ADR) or an entry in the project's technical documentation.

A minimal record includes:

| Field | Content to Record |
|---|---|
| Context | The problem and why exploration was needed. |
| Question | The uncertainty to reduce. |
| Options | Alternatives considered. |
| Method | Dataset, environment, test approach, and measurements. |
| Results | Evidence, metrics, and failing cases. |
| Decision | Select, discard, defer, or explore further. |
| Rationale | Why the decision fits requirements. |
| Remaining risks | What remains unverified and how to monitor it. |
| Next actions | Tests, implementation tasks, contract tests, or follow-up spikes. |
| Owner and date | Author, reviewer, and decision timestamp. |

Do not just write "chose library A because it is better". Record which criteria A satisfied, which B failed, what evidence supports it, and the limits of the experiment. This helps future team members understand the decision and avoid repeating the same investigation.

## 20. Sharing Results and Reviewing the Spike

A spike should not remain knowledge stored only on one person's machine. Before wrapping up, share:

- Agreed question and timebox.
- What was tested and what was not tested.
- Reproducible evidence.
- Results compared against criteria.
- Risks and limitations.
- Recommendations and decisions needing sign-off from stakeholders.

Spike reviews focus on evidence quality and decision soundness, without demanding production-grade structure in experimental code. Even so, reviewers must be able to understand how to run it and verify results. If the spike involves security, sensitive data, or paid services, an accountable owner must approve scope and environment usage permissions.

## 21. Signs a Spike Is Going Off Track

- **Overly broad question:** unclear what needs answering to finish.
- **No timebox:** exploration keeps expanding without a decision.
- **Building the whole product:** spike code gradually turns into untested implementation.
- **Changing multiple variables at once:** results cannot tell which factor caused the difference.
- **No success criteria:** choosing an option based on gut feeling.
- **Unrepresentative data:** good results on tiny samples that fail on realistic data.
- **Testing only the happy path:** ignoring timeouts, errors, malformed data, or recovery.
- **Uncontrolled benchmarks:** comparing across different environments, omitting versions, or running only once.
- **Ignoring operational risks:** overlooking logging, security, support, licensing, or upgrades.
- **Not recording results:** others have to start over or misunderstand the decision.
- **Shipping experimental code to production:** carrying shortcuts, secrets, or unsafe config along.
- **Never returning to TDD:** exploratory knowledge is not converted into tests guarding product behavior.

## 22. Process for Conducting a Spike

A concise process might look like this:

1. **State the uncertainty:** identify what is unknown and which decision depends on it.
2. **Check existing answers:** read official docs, schemas, known issues, or ask technology owners.
3. **Write a testable question:** bound the scope and conditions.
4. **Set hypothesis and criteria:** define pass/fail conditions and test data.
5. **Timebox:** set owner, deadline, and stop criteria.
6. **Create an isolated environment:** use a sandbox, synthetic data, and non-production config.
7. **Run a small experiment:** vary one factor at a time and save evidence.
8. **Assess limitations:** separate what is verified from what remains unknown.
9. **Review results:** inspect evidence and recommendations with stakeholders.
10. **Record the decision:** select, reject, defer, or propose a follow-up spike.
11. **Clean up:** remove unneeded test resources and secure retained artifacts.
12. **Return to product development:** translate requirements into tests and implement via TDD.

```mermaid
flowchart TD
    A[Identify technical uncertainty] --> B[Check docs and existing knowledge]
    B --> C{Sufficient evidence?}
    C -->|Yes| D[Record decision]
    C -->|No| E[Define question, hypothesis, and criteria]
    E --> F[Timebox and isolate environment]
    F --> G[Run small experiment]
    G --> H[Collect and review evidence]
    H --> I{Enough basis to decide?}
    I -->|No| J[Record unknowns and next actions]
    I -->|Yes| D
    D --> K[Design contract and TDD tests]
    K --> L[Controlled production implementation]
```

## 23. Checklist Before, During, and After a Spike

**Before starting**

- [ ] Is the question tied to a specific technical decision?
- [ ] Have existing documentation or evidence been checked?
- [ ] Are scope and success criteria observable/measurable?
- [ ] Are representative data and a suitable environment available?
- [ ] Are the timebox, owner, and stop criteria clear?
- [ ] Are safety limits on data, credentials, cost, and production in place?

**During execution**

- [ ] Does the experiment test only the chosen question?
- [ ] Are conditions held steady for a fair comparison?
- [ ] Are results and tool versions recorded?
- [ ] Are key errors and limits tested rather than only the happy path?
- [ ] Is scope expansion outside the timebox avoided?

**At completion**

- [ ] Does the conclusion clearly separate verified facts from unknowns?
- [ ] Is there enough evidence for others to review or rerun?
- [ ] Are the decision and rationale documented?
- [ ] Are remaining risks and next actions clear?
- [ ] Is spike code isolated, cleaned up, or clearly marked?
- [ ] Have results been converted into appropriate contracts and TDD tests?

Spikes help teams reduce uncertainty before investing in a major solution. An effective spike has a narrow question, clear criteria, a finite timebox, a safe environment, and reviewable evidence. The outcome may be picking a direction, ruling out an option, or identifying what to investigate next. When acquired knowledge is turned into decisions, contracts, and TDD tests, the team avoids implementing on assumptions while preserving the long-term quality of production code.
