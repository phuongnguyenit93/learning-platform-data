# Confusing Green Tests with Complete Requirements or Bug-Free Software

A passing test suite is a good signal, yet that signal is only meaningful within the scope of what has been specified and executed. If tests miss a business rule, use wrong expected values, skip a critical branch, or mock away too many dependencies, the entire suite can still be green while the software still contains bugs.

In Test-Driven Development (TDD), Red–Green–Refactor builds behavior in small cycles. A red test indicates a concrete example is not yet met; a green test indicates the current implementation satisfies the written assertions; Refactor improves structure while preserving protected behaviors. None of these steps proves by itself that requirements are complete or that every real-world scenario works properly.

This lesson analyzes the limits of test evidence and how to avoid over-concluding from a green suite. You will learn how to inspect requirement quality, expected values, assertions, coverage, and test run configurations; add risk-based testing; and combine exploratory testing, reviews, static analysis, integration testing, and production observability to raise confidence.

## 1. What Does a Green Suite Actually Prove?

When a test runner reports success, the exact conclusion is: **the tests discovered and executed in that run completed with no reported failures**. This result depends on:

- Which tests were discovered and executed.
- The input data and initial state of each test.
- The assertions written.
- Where expected values came from.
- Environment, configuration, and dependency versions.
- Tests that were skipped, disabled, or quarantined.
- Which parts of the system were simulated and which ran for real.

A green suite does not by itself prove that:

- All requirements have been gathered and understood correctly.
- Every state, boundary value, and input combination has been tested.
- Expected values in tests reflect actual business policy.
- Production databases, brokers, external services, and configs behave like the test environment.
- The system is secure, fast, usable, or resilient.
- No race conditions, security flaws, or rare bugs remain.
- All intended tests actually executed.

Treat a green result as bounded evidence, not an absolute certification of quality.

## 2. Distinguishing Complete Requirements from Complete Tests

A test can only check behaviors that have been described. If requirements omit a case, the test suite can thoroughly verify the stated requirements while still missing behavior users need.

For example, a requirement states: "Orders from 500,000 VND get free shipping." That sentence does not yet answer:

- Is the 500,000 mark calculated before or after discounts?
- Does the shipping fee count toward the threshold?
- Does it still apply to cancelled orders?
- Does it apply to all regions and delivery methods?
- At which step are monetary values rounded?
- Does a partially refunded order need re-evaluation of the condition?

If the team only writes tests for 600,000 VND and 400,000 VND, the suite can be green even though exact handling at the boundary has never been agreed upon.

Before writing tests, clarify business examples and boundary conditions. A table of examples exposes gaps:

| Case | Subtotal Before Discount | Discount | Question to Resolve |
|---|---:|---:|---|
| Below threshold | 490,000 | 0 | Is a fee charged? |
| At threshold | 500,000 | 0 | Is shipping free? |
| Above threshold | 510,000 | 0 | Is shipping free? |
| Meets threshold before discount | 520,000 | 30,000 | Is threshold checked before or after discount? |
| Cancelled order | 600,000 | 0 | Is a delivery request still created? |

ATDD and BDD can help the team align on examples before implementing. Product owners, domain experts, testers, and developers must clarify terms and expected outcomes together. Gherkin or tooling does not replace that conversation.

## 3. Tests Cannot Protect a Requirement the Team Does Not Know Yet

Requirements can be missing because:

- Users describe common flows while forgetting exceptional cases.
- Rules sit in another document or are only passed along verbally.
- Different stakeholders interpret the same term differently.
- Legacy systems contain undocumented implicit behavior.
- Regulations or policies change.
- Operational conditions only emerge at production scale.

Create a simple traceability matrix to see which requirements have corresponding examples, tests, and evidence:

| Requirement or Risk | Agreed Example | Suitable Test | Additional Evidence |
|---|---|---|---|
| Shipping fee calculation | Below, at, and above threshold | Unit/parameterized | Business confirmation |
| Unique email | Two customers with the same email | DB integration | Migration/schema review |
| No duplicate payments | Retry with the same idempotency key | Component/integration | Provider reconciliation |
| Admin authorization | Regular user accessing endpoint | Security integration | Threat modeling |
| Response time | p95 under target | Performance test | Production monitoring |

The matrix need not turn into heavy documentation. Its goal is revealing requirements lacking examples, risks lacking tests, or tests sitting at the wrong tier.

## 4. Expected Values in Tests Can Also Be Wrong

Tests are often treated as the oracle: they state which outcome is right. Yet an expected value is not automatically right simply because it is written in an assertion.

A test can be green yet wrong because:

- The author misunderstood the requirement.
- Expected was copied from the current implementation.
- The expected formula reused the same algorithm as production.
- Fixtures held faulty data treated as reference data.
- Golden files were generated from a buggy version.
- The test verified only part of the result.
- Assertions used tolerances or comparisons too loose, masking discrepancies.

For instance, if both production and test call a buggy rounding helper, both sides can produce the same value:

~~~java
@Test
void calculatesTax() {
    BigDecimal actual = taxCalculator.calculate(amount);
    BigDecimal expected = LegacyTaxFormula.calculate(amount);

    assertEquals(0, expected.compareTo(actual));
}
~~~

If `LegacyTaxFormula` shares the same bug as `TaxCalculator`, the test remains green. Expected values must be determined independently, such as from domain-expert-approved examples, verified reference spreadsheets, or simple reference calculations.

For complex algorithms, multiple distinct oracles can be used: fixed examples, properties, independent reference implementations, and data reconciliation checks. Never let tests merely verify that the implementation agrees with itself.

## 5. Weak Assertions Let Tests Stay Green While Behavior Is Wrong

A test may execute the right method yet have assertions that fail to check what matters.

For example:

~~~java
@Test
void createsOrder() {
    OrderService service = new OrderService(repository);

    service.create(request);

    assertNotNull(request);
}
~~~

The assertion only confirms the `request` variable is non-null. It does not prove the order was created or persisted properly. A more meaningful assertion must inspect the returned result, persisted state, or contract observable by the caller.

For example:

~~~java
@Test
void createsOrderForValidRequest() {
    Order result = service.create(validRequest());

    assertAll(
        () -> assertNotNull(result.id()),
        () -> assertEquals(OrderStatus.DRAFT, result.status()),
        () -> assertEquals("customer-42", result.customerId())
    );
}
~~~

Signs of weak assertions:

- Only checking that the input object is non-null.
- Only checking that the method does not throw an exception even though the return value needs verification.
- Using `assertTrue(true)` or assertions independent of actual output.
- Calling a method without verifying contract-relevant state, output, or side effects.
- Checking only one field when the behavior has multiple postconditions.
- Overly broad string comparisons or inappropriate tolerances.

Read each assertion and ask: if the implementation skipped its main job, would the test still pass? If yes, the test is not proving what it claims.

## 6. High Coverage Does Not Mean High Quality

Line coverage tells which lines ran. Branch coverage tells which conditional branches were traversed. They are helpful for spotting untouched regions, yet do not prove tests verified the right results.

For example, a test can call a fee-calculation function, traverse both the free and paid branches, yet never assert the returned amount. Coverage rises while calculation bugs slip past.

| Metric | Can Answer | Cannot Answer by Itself |
|---|---|---|
| Line coverage | Which lines ran? | Was the result checked properly? |
| Branch coverage | Which branches were traversed? | Would assertions catch a wrong branch? |
| Method coverage | Which methods were invoked? | Is the method contract right? |
| Mutation score | Were certain simulated faults caught by tests? | Will all real-world bugs be caught? |
| Requirement coverage | Which requirements have linked tests? | Are requirements complete and right? |

100% line coverage does not prove software is bug-free. Tests can execute every line with wrong expected values, or miss bugs in integrated environments.

Use coverage as a map for asking questions, not as the sole target. When a high-risk area lacks tests, add meaningful assertions and examples rather than merely increasing executed line count.

## 7. Mutation Testing Helps Evaluate Assertions, Yet Also Has Limits

Mutation testing introduces deliberate small changes into code, such as flipping `>` to `>=`, removing a condition, or replacing a return value. If tests remain green, the suite may fail to catch that change.

Mutation score is typically calculated as:

\[
\text{Mutation score}
=
\frac{\text{Mutants detected by tests}}
{\text{Evaluated mutants}}
\times 100\%
\]

A mutant can be behaviorally equivalent or un-evaluatable in the current environment, so understanding how the tool classifies the denominator is important.

Mutation testing is useful for finding tests missing assertions, yet does not prove every possible bug will be caught. Mutants only represent a set of tool-generated changes. Nor does it verify undocumented requirements or production integration.

Use mutation testing selectively on critical logic, algorithms, monetary calculations, authorization, or bug-prone modules. Treat surviving mutants as investigation prompts, rather than automatically adding assertions merely to boost the score.

## 8. A Green Suite Report Might Not Have Run Enough Tests

Summary results can be misleading if tests are:

- Marked Disabled or Ignored.
- Skipped due to assumptions or environment conditions.
- Excluded from the build via tags, profiles, or filters.
- Missed by test discovery.
- Quarantined and omitted from the main pipeline.
- Executed only nightly instead of on pull requests.
- Turned off when configuration or services are missing.
- Never executed because the build stopped at an earlier step.

Inspect the test report, not just the pipeline's green icon. Check counts of discovered tests, executed tests, passed, failed, skipped, and aborted tests.

Example with JUnit:

~~~java
@Disabled("Temporarily disabled during investigation")
@Test
void checksCriticalPaymentBehavior() {
    // This test is not executed.
}
~~~

If critical tests stay `@Disabled` long-term, a green suite does not protect that behavior. Quarantines need a reason, owner, ticket, and resolution deadline. Reports should show which tests did not run and why.

## 9. Too Many Mocks Can Hide Integration Bugs

Mocks help isolate a dependency to test a component's logic. Yet mocks only reflect behavior configured by the test. They do not prove the real system behaves the same way.

For example, mocking a repository to return a valid `Customer` does not verify:

- Whether the SQL query is valid.
- Whether migrations create columns and constraints.
- Whether the ORM maps enums accurately.
- Whether transactions commit.
- Whether lazy relationships work inside real transactions.

Mocking an HTTP client also does not prove the external endpoint accepts the payload, authentication, or headers.

A balanced strategy:

- Unit tests use real objects for pure logic.
- Stubs/fakes for dependencies requiring control.
- Integration tests for databases, brokers, and adapters.
- Contract tests for protocols between producers and consumers.
- Selective end-to-end tests for critical journeys.

Not every test needs to call real systems. However, risky boundaries must be verified at a tier where real behavior is observable.

## 10. Tests in Environments Differing from Production Can Miss Bugs

Local and CI environments can differ from production in:

- Database engine, version, and collation.
- Timezone, locale, and date formatting.
- Operating system, filesystem, and permissions.
- JDK, runtime, and libraries.
- Transaction, connection pool, and cache settings.
- Environment variables, feature flags, and secrets.
- Brokers, retry policies, and network timeouts.
- CPU count, memory, and concurrent load.

For example, H2 may accept or evaluate a SQL expression differently from PostgreSQL. Passing tests on H2 do not prove production migrations run cleanly on PostgreSQL.

For critical constraints, SQL dialects, or locking, run integration tests against the production-equivalent engine, often via Testcontainers or managed test environments. For deployment configuration, check manifests, secrets, and startup health in an appropriate pipeline.

## 11. Functional Tests Do Not Prove Non-Functional Qualities

A feature can return the right answer while still failing operational requirements.

| Quality | Example Risk | How to Evaluate |
|---|---|---|
| Performance | API is accurate yet p95 is too high | Load/stress tests, profiling |
| Scalability | Rising load clogs queues | Soak tests, capacity tests |
| Security | Unauthorized users still read data | Security tests, threat modeling |
| Accessibility | Flow works with mouse yet fails with keyboard | Accessibility audits and testing |
| Resilience | Service crash loses tasks | Fault injection, recovery tests |
| Availability | One failing dependency halts entire system | Resilience tests, failover |
| Observability | Errors occur without useful traces/logs | Telemetry review, incident exercises |
| Compatibility | Old clients break after deployment | Contract and compatibility tests |

Do not expect a functional unit test suite to answer all of these questions. Turn non-functional requirements into measurable targets and check them with suitable tools.

## 12. Security Testing Needs Its Own Threat Model

A green suite can still miss:

- Broken access control between two tenants.
- IDOR: swapping an ID in a URL to read another user's resource.
- Injection via queries, templates, or commands.
- Sensitive data leaked in logs or responses.
- Expired tokens still being accepted.
- Misconfigured CORS or cookies.
- Secrets written into artifacts.
- Race conditions between permission checks and data updates.

Testing that an endpoint returns 200 for a valid user is not enough. Test invalid roles, resources owned by others, expired tokens, and alternative access paths.

Combine automated security tests with threat modeling, access-control reviews, dependency scanning, and deeper testing when risk is high. Do not use coverage or test counts as a proxy for security.

## 13. Sequential Tests Do Not Prove Concurrency Safety

A test suite can run sequentially and stay green while production serves concurrent requests or workers updating the same data.

For instance, two transactions both read stock count as 1 and both reserve one item. Sequential unit tests do not reproduce both passing the check before writing.

Identify invariants under contention and verify them with appropriate mechanisms:

- Optimistic locking or version columns.
- Transaction isolation.
- Conditional updates.
- Unique constraints or idempotency keys.
- Barriers/latches to create deterministic interleaving.
- Integration tests with a real database.

For asynchronous processing, test out-of-order callbacks, timeouts, retries, duplicate messages, and cancellation. Do not use `Thread.sleep` to simulate races. Control `Future`, schedulers, or synchronization primitives.

## 14. Small Test Datasets Can Miss Rare Interactions

A few fixed fixtures keep tests readable yet may fail to cover enough combinations. Property-based testing, fuzzing, and combinatorial testing can supply broader inputs.

Examples:

- Property: order total is non-negative when all lines have non-negative prices.
- Property: reordering line items does not change the subtotal.
- Fuzzing: parser does not crash on arbitrary byte sequences within bounds.
- Pairwise: every pair of payment status and customer type is tested at least once.
- Boundary: testing just below, directly at, and just above limits.

These techniques still have limits. Generators may fail to produce the bug-triggering structure; fuzzing does not prove every input was tried; pairwise does not cover all three-way interactions. When a failure occurs, save the seed and counterexample, shrink the input, and add an explicit regression test.

## 15. Exploratory Testing Uncovers Questions Not Yet Written as Tests

Automated tests execute scenarios already described. Exploratory testing lets testers learn the system, form hypotheses, and try unanticipated flows.

It is especially useful when:

- Requirements are still vague.
- The UI has many states and interaction paths.
- Users can execute unusual sequences of actions.
- Multiple features interact.
- Actual behavior depends on data or context.
- Usability and message clarity need evaluation.

Exploratory testing does not replace a regression suite. When a bug is found, record the conditions, confirm the expected behavior, create an automated test at the right tier, and retain it. Manual discoveries thus become lasting protection.

## 16. Combining Quality Assurance Methods

No single tool replaces all others:

| Method | Primary Evidence | Limitations |
|---|---|---|
| Unit tests | Small rules work on concrete examples | Do not verify real integration |
| Integration tests | Components and infrastructure cooperate | Cover only tested configs and cases |
| Contract tests | Producer/consumer compatibility per contract | Do not prove all runtime flows |
| E2E tests | Critical user journeys | Slow, hard to diagnose, still just a sample |
| Exploratory testing | Uncovers unanticipated behaviors | Not automatically repeatable unless captured |
| Static analysis | Certain structural, type, and rule flaws | Lacks full business understanding |
| Code review | Design rationale, readability, and risks | Depends on reviewer skill and context |
| Mutation testing | Whether tests detect certain wrong edits | Mutants only represent one set of faults |
| Performance/security testing | Certain non-functional qualities | Requires accurate load and threat models |
| Production monitoring | Real behavior post-deploy | Detects after running; must protect users |

The goal is building complementary layers of evidence. A bug slipping past unit tests may be caught by integration tests; an unanticipated behavior may be spotted by exploratory testing; telemetry may reveal issues occurring only under real load.

## 17. Synthesis Example: Green Suite Yet Wrong Fee at the Boundary

Suppose an application calculates shipping fees by weight:

- 0 to 1 kg: 20,000 VND.
- Over 1 kg up to 5 kg: 35,000 VND.
- Over 5 kg: 50,000 VND.

The current suite only checks 0.5 kg and 3 kg. Both tests are green. However, requirements never clarified which tier 1 kg falls into or whether weight is rounded before or after tier selection.

A team might accidentally implement:

~~~java
if (weight <= 1.0) {
    return 20_000;
}
if (weight < 5.0) {
    return 35_000;
}
return 50_000;
~~~

If expected at 5 kg is the 35,000 tier yet the implementation returns 50,000, current tests miss it because there are no boundary examples.

How to handle:

1. Confirm with business stakeholders exact handling at 1 kg and 5 kg.
2. Clarify units, precision, and rounding rules.
3. Write tests for 0, 1, just above 1, just below 5, exact 5, and just above 5.
4. Add properties or data tables across the weight domain.
5. Check which unit the API accepts and how unit conversions work.
6. If fees are computed across multiple services, add contract/integration tests.
7. Monitor production data to spot anomalous distributions or inputs.

New tests can be green once the implementation is right. Still, the conclusion remains only that the described cases are protected; if shipping regulations change, requirements and tests must be updated.

## 18. Reading CI Results Accurately

When checking pipelines, look beyond final status:

- How many tests were discovered?
- How many tests actually ran?
- How many tests were skipped, aborted, or disabled?
- Were any tests retried?
- Were integration, contract, security, or performance jobs skipped?
- Did tests run on the right JDK, database, and profile?
- Are report artifacts complete?
- Were coverage or mutation thresholds lowered?

A "build successful" report may mean only compilation and a selective test subset passed. Know which test groups the pipeline runs and which groups run on a separate schedule.

Do not call a suite "completely green" if high-risk tests are skipped or quarantined. Explicitly state limitations in pull requests and release notes.

## 19. Using TDD Without Turning Tests into a Complete Spec of the World

TDD guides design using small examples. Each cycle should:

1. Pick one meaningful behavior.
2. Write a test with verified expected values.
3. Run the test and observe Red for the unmet behavior.
4. Write minimal code to reach Green.
5. Refactor and re-run relevant tests.

Over many cycles, the suite builds a body of evidence for defined behaviors. Yet the team still needs to inspect questions outside current examples:

- Are any requirements still unclarified?
- Are any edge cases still undescribed?
- Are any integration boundaries only mocked?
- Are any non-functional qualities unmeasured?
- Are any tests no longer running or no longer representing current behavior?
- Are there new risks from changed architecture, load, or environment?

TDD is not a promise that tests will catch every bug. It is a fast-feedback development approach helping the team turn current understanding into executable checks and update that understanding whenever something new is learned.

## 20. False Conclusions to Avoid

**"100% coverage means no bugs left."** Coverage only describes tool-measured execution. Inspect assertions, expected values, mutations, and unprotected risks.

**"All tests are green, so requirements are complete."** Tests cannot verify what has not been described. Clarify examples with domain authorities.

**"Mock tests pass, so the external service works."** Mocks only verify test setup. Contract or integration tests are needed for real adapters.

**"Green CI means every test ran."** Tests can be filtered, skipped, or disabled. Check counts and discovery reports.

**"Tests aren't flaky, so the system is deterministic."** Tests may not have triggered race-inducing schedules. Test concurrency and async under proper conditions.

**"No bugs reported means no bugs exist."** Bugs may not have been triggered or observed yet. Combine monitoring, logging, tracing, and incident processes.

**"Adding lots of tests fixes every gap."** Duplicate tests or weak assertions slow the suite without increasing protection. Prioritize tests by risk and evidence quality.

**"Exploratory testing is unneeded once automated."** Testers uncover unmodeled questions and flows. Turn valuable findings into regression tests.

## 21. Confidence Assessment Process After a Green Suite

After an important change, a short process can be used:

1. **Confirm scope:** Know exactly which test groups ran and which did not.
2. **Inspect requirements:** Confirm expected values and boundary cases with authoritative sources.
3. **Evaluate assertions:** If the implementation skips core behavior, will tests fail?
4. **Inspect coverage:** Which areas went unexecuted or lack representative branches?
5. **Review targeted mutations:** Are common faulty edits caught?
6. **Check boundaries:** Do real databases, brokers, APIs, and configs have suitable tests?
7. **Evaluate non-functional aspects:** Is there evidence for performance, security, accessibility, and resilience?
8. **Exploratory testing:** Are there unusual flows or new hypotheses to test?
9. **Check telemetry/production risk:** Did any change invalidate old assumptions?
10. **Document remaining limits:** Explicitly record what was not tested and risk-mitigation plans.

Not every small change needs every step. Scale scope to impact, bug history, and the cost of wrong behavior.

## 22. Checklist to Avoid Over-Concluding from a Green Suite

Before declaring a change sufficiently tested within its intended scope, ask:

- [ ] Which tests were actually discovered and executed?
- [ ] Are any tests disabled, skipped, aborted, quarantined, or filtered?
- [ ] Do expected values come from independent, confirmed sources?
- [ ] Will assertions fail if the core behavior is bypassed?
- [ ] Have key boundary cases and error states been described?
- [ ] Are any business requirements or assumptions still unclarified?
- [ ] Is coverage used as a gap-finding tool rather than absolute proof?
- [ ] Was mutation testing or assertion review used for high-risk logic?
- [ ] Are mocks hiding real databases, brokers, or APIs?
- [ ] Does the test environment match production on critical points?
- [ ] Were concurrency, timeouts, retries, and duplicates checked where relevant?
- [ ] Do security, performance, accessibility, and resilience have separate criteria?
- [ ] Did exploratory testing or reviews look for un-automated questions?
- [ ] Are telemetry and production response plans adequate to catch remaining issues?
- [ ] Are untested limitations clearly documented?

A green suite is an important feedback milestone in TDD, yet not proof that requirements are complete or software is bug-free. Its value depends on the quality of requirements, expected values, assertions, test scope, and execution environment. Combine automated tests with integration checks, non-functional evaluations, exploratory testing, reviews, and production observability. When a gap is found, turn it into a tested example or invariant at the right tier. Thus, every Red–Green–Refactor cycle expands evidence of right behavior without creating confidence beyond what the suite actually proves.
