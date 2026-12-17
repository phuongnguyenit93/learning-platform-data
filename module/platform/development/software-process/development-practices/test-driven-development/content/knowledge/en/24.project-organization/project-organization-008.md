# Managing Requirement Changes Alongside Code and Test Examples

In the **Project Organization** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, software requirements can change when users give feedback, regulations update, real-world data differs from expectations, or the team uncovers new risks. When requirements change, related source code and test examples must be reviewed in sync. Editing only the implementation leaves documentation and tests describing obsolete behavior. Changing only expected values to make the suite green risks accidentally legitimizing unverified behavior.

TDD turns a clarified change into a verifiable sequence of steps: update acceptance examples, run tests to observe Red, change just enough code to reach Green, then refactor and re-run related tests. To pull this off in a project with multiple people and components, the team must manage requirement sources, impact scope, links between requirements and tests, and how changes are released.

This article explains how to coordinate four artifacts together: **requirements**, **acceptance examples**, **source code**, and **the test suite**. The goal is for every change to have a clear rationale, well-defined scope, verification evidence, and traceability back to the decision behind current behavior.

## Why Must Requirement Changes Travel with Code and Tests?

Requirements are typically expressed in natural language, whereas tests and code must express them as concrete conditions. During development, these artifacts can drift apart:

- Requirement docs state a new threshold, yet tests still use the old threshold.
- Tests already changed expected values, yet the implementation has not changed.
- Code already supports a new rule, yet API contracts or user docs remain outdated.
- An old test is deleted with no new test protecting the replacement behavior.
- A change in a shared module affects callers or other integrated systems.
- A rule takes effect from a specific date, yet running versions and historical data are not distinguished.

A complete change must be able to answer:

1. What is changing and why?
2. Which behaviors stay unchanged, and which are replaced?
3. Which components, tests, and documents are affected?
4. Which examples prove the new behavior?
5. How will it be released, monitored, and rolled back if issues arise?

If the team cannot answer these questions, it does not yet have enough information to turn the requirement into a safe change.

## Classifying Changes Before Editing

Not all new requirements carry the same impact. Classify the change to know what needs updating:

| Change type | Meaning | Example | What to review |
|---|---|---|---|
| Clarification | Expressing an already agreed point more precisely | Defining whether a threshold applies before or after tax | Update descriptions and add distinguishing examples |
| Extension | Adding new cases while preserving old contracts | Adding a new payment method | Add acceptance examples, tests, and implementation |
| Modification | Changing existing outcomes or rules | Changing the free-shipping threshold | Identify replaced old tests and new tests |
| Deprecation/Removal | Discontinuing support for a behavior or API | Removing a coupon type | Check callers, compatibility, and deprecation timeline |
| Non-functional change | Changing performance, security, availability, or operational targets | Requiring a lower p95 latency | Add measurement methods, thresholds, and appropriate tests |

In particular, distinguish clarifications from modifications. If wording merely clarifies a behavior already agreed upon, tests may only need additions to remove ambiguity. If business outcomes truly change, the team must record the new decision and evaluate impacts on data, APIs, customers, and callers.

## Identifying the Source of Truth and Recording Decisions

A project should have a recognized place to store approved requirements. That place may be an issue tracker, backlog, specification document, or requirement management system. Source code and tests express how the contract is implemented, yet readers should not have to reverse-engineer all product intent solely from test names.

For every significant change, record:

- Requirement or ticket identifier.
- Description of behavior before and after the change.
- Rationale and evidence leading to the change.
- Authorized business approver.
- Effective date or version.
- Cases kept unchanged and exceptions.
- Affected components, APIs, data, and tests.
- Remaining risks and release plan.

A brief decision log helps maintainers understand why a threshold, status, or rule was chosen. Do not duplicate entire ticket contents in many places; maintain one canonical source and link from commits, pull requests, or test reports to that requirement ID.

## Analyzing Impact Before Editing Code

Before writing code, locate points that may depend on the changing behavior. A business change can reach further than the immediate method:

- User stories, acceptance criteria, and user guides.
- Unit tests, parameterized tests, property tests, and regression tests.
- Services, policies, domain models, and configuration.
- API requests/responses, schemas, and contract tests.
- Repositories, queries, migrations, and stored data.
- Messages/events, consumers, and downstream systems.
- UIs, notifications, reports, and analytics.
- Logs, metrics, alerts, and dashboards.
- Feature flags, deployment configuration, and rollback procedures.

A short impact table can help:

| Component | Review question | Evidence to update |
|---|---|---|
| Requirements | Are conditions and exceptions clear in the new rule? | Approved ticket/spec |
| Acceptance examples | Are there examples just below, right at, and just above boundaries? | Example table or scenario |
| Unit tests | Does the policy test the new logic properly? | Red/Green tests |
| Integration tests | Are repositories and transactions affected? | Tests with real components |
| API/consumer | Will callers observe a contract change? | Contract tests and versioning |
| Data | Does existing data require transformation? | Migrations and data checks |
| Operations | Can post-deploy errors be detected? | Metrics, logs, alerts, and rollback plan |

Not every change touches every row. The table forces the team to examine relevant boundaries and state explicitly why a component needs no edits.

## Running Example: Changing the Free-Shipping Threshold

Suppose the store's current rule grants free shipping on eligible orders from 500,000 VND. After cost analysis, product decides to raise the threshold to 600,000 VND.

Before writing tests, clarify:

- The threshold is denominated in VND.
- The eligible value is the item subtotal after discounts.
- Taxes and shipping fees are not included in the threshold calculation.
- Orders equal to the threshold receive free shipping.
- Below the threshold, the standard shipping fee is 30,000 VND.
- The new rule takes effect starting from an agreed release version.

If these conditions remain unconfirmed, test examples may lock in the wrong calculation. For instance, using a tax-inclusive total might qualify an order even though the discounted merchandise subtotal fell short.

### Updating Acceptance Examples

| Eligible subtotal after discount | Outcome under old rule (500,000) | Outcome under new rule (600,000) |
|---:|---:|---:|
| 499,999 | Fee 30,000 | Fee 30,000 |
| 500,000 | Free | Fee 30,000 |
| 599,999 | Free | Fee 30,000 |
| 600,000 | Free | Free |
| 600,001 | Free | Free |

The table highlights two old examples requiring special attention: 500,000 and 599,999. Under the new contract, neither qualifies for free shipping anymore. Examples below 500,000 and from 600,000 upward retain their prior outcomes.

Explicitly record the effective date and applicable version if the system must process orders created under the old policy. Never silently apply new rules to historical data if product requires preserving the decision made at order placement time.

### Writing New Tests Before Changing the Implementation

Suppose the current implementation uses a 500,000 VND threshold. Tests for the new contract can use a JUnit 5 parameterized test:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingPolicyTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @ParameterizedTest
    @CsvSource({
        "499999, 30000",
        "500000, 30000",
        "599999, 30000",
        "600000, 0",
        "600001, 0"
    })
    void calculatesFeeUsingUpdatedThreshold(
        long eligibleSubtotal,
        long expectedFee
    ) {
        assertEquals(
            expectedFee,
            policy.feeFor(eligibleSubtotal)
        );
    }
}
~~~

When run against the old implementation, the 500,000 and 599,999 rows fail because the code still grants free shipping. This is a meaningful Red: the new test accurately expresses the confirmed change and fails because the old logic does not satisfy the new contract.

Minimal implementation:

~~~java
final class ShippingPolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 600_000;
    private static final long STANDARD_FEE = 30_000;

    long feeFor(long eligibleSubtotal) {
        if (eligibleSubtotal < 0) {
            throw new IllegalArgumentException(
                "eligible subtotal must be non-negative"
            );
        }

        return eligibleSubtotal >= FREE_SHIPPING_THRESHOLD
            ? 0
            : STANDARD_FEE;
    }
}
~~~

After updating, re-run the parameterized test to achieve Green. Then refactor if needed—such as moving thresholds and fees into a market- or version-configured policy. If the threshold is a fixed domain rule, avoid building complex abstractions just to replace a constant.

Add tests for negative values if inputs can arrive across untrusted boundaries:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingPolicyBoundaryTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @Test
    void rejectsNegativeEligibleSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.feeFor(-1)
        );
    }
}
~~~

### Updating Old Tests Intentionally

If an older test named **grantsFreeShippingAtOldThreshold** expected 0 at 500,000 VND, that test no longer describes the new contract. Three options exist depending on purpose:

- Replace it with a test confirming 500,000 VND incurs the fee under the new policy.
- Retain the old test as a versioned/historical-policy test if the system still processes orders under the prior policy.
- Delete the test if the old behavior is no longer supported and no callers or data depend on it.

Do not mass-replace every expected `0` with `30,000` in bulk. Read each test to see whether it verifies thresholds, customer tiers, coupon codes, delivery zones, or historical policies. An older test checking a VIP exception might still hold true.

## Using Decision Tables to Avoid Missing Combinations

When a rule depends on multiple conditions, acceptance examples should reflect important partitions. For example, free shipping may depend on both threshold and delivery zone:

| Eligible value | Standard zone | Remote zone |
|---:|---|---|
| Below 600,000 | Standard fee | Remote-zone fee |
| 600,000 or above | Free | Remote-zone fee |

If the new rule only changes the threshold for the standard zone, do not accidentally alter the remote-zone policy. Writing dedicated tests for different branches preserves existing exceptions.

With multiple conditions, use decision tables or parameterized tests. Every row should have clear business meaning and an explicit expected value. Do not mechanically generate every combination when many combinations are invalid; instead, state preconditions and reasons for exclusion.

## Managing Changes with Red–Green–Refactor

A requirement-change cycle can be structured as follows:

1. **Clarify the requirement:** confirm conditions, exceptions, effective date, and expected outcomes.
2. **Record the decision:** update the canonical requirement source and link to the ticket or change request.
3. **Analyze impact:** identify affected code, tests, APIs, data, docs, and callers.
4. **Update examples:** add or adjust acceptance examples to represent both new and preserved behaviors.
5. **Run Red:** write tests first and confirm they fail specifically for the change to be implemented.
6. **Implement Green:** apply minimal code changes to pass new tests while keeping unchanged contracts intact.
7. **Refactor:** improve design, naming, and boundaries without changing verified outcomes.
8. **Regression:** re-run related tests across appropriate unit, integration, contract, and E2E layers.
9. **Update docs and operations:** revise API docs, guides, metrics, alerts, and release notes.
10. **Release and monitor:** roll out according to plan, observe real behavior, and keep rollback options ready.

If a new test fails due to setup, data, or unavailable dependencies, that is not yet valid Red evidence for the requirement. Before implementing, confirm the test runs properly and its assertions distinguish old behavior from new behavior.

## Tracing Requirements to Examples, Tests, and Code

Traceability helps the team know which tests protect a requirement and which components to review when a requirement changes.

A minimal traceability table:

| Requirement ID | Acceptance example | Test | Primary component |
|---|---|---|---|
| SHIP-17 | Fee charged below threshold | `chargesFeeBelowThreshold` | `ShippingPolicy` |
| SHIP-17 | Free shipping at threshold | `grantsFreeShippingAtThreshold` | `ShippingPolicy` |
| SHIP-17 | Threshold evaluated after discount | `usesDiscountedSubtotal` | `CheckoutService` |
| SHIP-17 | Older orders keep policy at creation time | `usesPolicyVersionAtOrderCreation` | `Order` and policy history |

Links can use IDs in test names, annotations, tickets, or test reports. Do not build a heavy traceability system for small projects; one consistent, searchable convention is usually more valuable than elaborate unmaintained metadata.

When `SHIP-17` changes, the team can locate all related examples and tests. Conversely, when a test fails, the ID traces back to the requirement and whoever approved the expected behavior.

## Maintaining Compatibility with Callers and Integrated Systems

Requirement changes can alter APIs or event contracts. If other callers rely on the old behavior, determine a transition path:

- **Compatible change:** adding optional fields or capabilities so existing callers keep working.
- **Breaking change:** removing fields, changing data types, or altering response semantics.
- **Versioned transition:** providing a new API version or a deprecation window.
- **Configuration-based transition:** using feature flags or policy versions during rollout.

For instance, if an API returns `shippingFee`, callers might assume a value of 0 when the subtotal is 500,000 VND. Raising the threshold leaves the response schema untouched, yet alters its semantics. That is still a contract change requiring caller notification and verification, even though no field was deleted.

For messages/events, check whether existing consumers can process new states. Contract tests and integration tests verify both structure and semantics between producers and consumers. If two versions must run side by side, specify the cutover date and how legacy support will be retired.

## Managing Historical Data and Migrations

Some requirement changes affect stored data. Distinguish between:

- New data created under the new rule.
- Old data continuing to keep the result calculated at creation time.
- Old data needing recalculation under the new policy.
- Data requiring extra fields or versions for accurate interpretation.

For example, orders placed before the effective date may need to retain old shipping fees for reconciliation. Computing fees dynamically with the current policy whenever reading an order would rewrite history over time. A suitable design might persist the finalized fee or the policy version applied at order creation.

If migration is required:

1. Write tests for reading both old and new data.
2. Determine whether the migration is safely repeatable (idempotent).
3. Validate data before and after transformation.
4. Keep backups or appropriate recovery procedures ready.
5. Roll out in stages if compatibility across multiple application versions is needed.
6. Monitor un-migrated record counts and migration errors.

Never alter historical data simply because new tests expect new outcomes. Effective-date rules and retention requirements must be confirmed separately.

## Non-Functional Changes Also Need Examples and Measurable Criteria

Requirements are not limited to business rules. When performance, security, or reliability targets change, translate them into verifiable conditions.

Examples:

- Performance: endpoint p95 latency stays under a threshold at a defined load and dataset.
- Security: users in another tenant cannot read or modify resources.
- Reliability: retrying an operation does not create duplicate transactions.
- Availability: the system meets a success rate over a defined observation window.
- Accessibility: key flows are operable via keyboard and state is announced to assistive technologies.

Do not use unit tests to directly measure a performance SLO. Link requirements to appropriate forms of evidence: benchmarks, load tests, security tests, contract tests, or exploratory sessions. TDD can still verify related deterministic rules, such as idempotency keys or permission checks.

## Collaborating Across the Team When Requirements Change

Good changes rely on alignment among people who understand the business, those who build it, and those who verify quality. A brief Three Amigos conversation works well:

- **Product/Business:** explains value, scope, and exceptions.
- **Development:** points out structure, dependencies, and technical risks.
- **Testing/QA:** asks about data, states, edge cases, and how outcomes are observed.

Review acceptance examples together before editing code. If two people interpret "order value," "on time," or "paid" differently, resolve the ambiguity before writing expected assertions.

When requirements change mid-implementation:

- Record the change in the ticket or change request.
- Identify which tests reflect the old decision.
- Mark clearly whether old examples are replaced or still supported.
- Update scope and estimates if impact grows.
- Notify affected callers, testers, and operations teams.
- Avoid silently adjusting tests or code without linking back to the decision.

## Structuring Pull Requests for Easy Review

A pull request for a requirement change should help reviewers follow the link between requirements and code. Its contents can include:

- Requirement/ticket ID and rationale for the change.
- Before-and-after behavior accompanied by acceptance examples.
- New tests, replaced tests, and preserved tests.
- Affected components and callers.
- Test results and the layers executed.
- Schema, API, event, or configuration changes.
- Release risks, feature flags, and rollback steps if applicable.

Keep changes in small vertical slices when possible. A single pull request that changes semantics, refactors an entire service, alters schemas, and changes APIs becomes hard to diagnose if regressions appear. When splitting is impractical, document the sequence of changes and verification evidence for each boundary.

## Common Mistakes When Managing Requirement Changes

- **Editing code before clarifying requirements:** implementations must be rewritten once exceptions emerge.
- **Changing only expected values in old tests:** can mask unapproved behavior.
- **Bulk-updating expected values:** misses the chance to catch tests protecting other contracts.
- **Deleting old tests immediately:** drops protection for data or callers still on the old policy.
- **Skipping caller analysis:** internal changes break APIs or other consumers.
- **Omitting effective dates:** historical data gets reinterpreted under new rules.
- **Running only unit tests:** misses migration, transaction, contract, or integration issues.
- **Forgetting docs and operations updates:** code is right while users and support teams misunderstand it.
- **Failing to record decisions:** maintainers cannot tell why a rule changed.
- **Not monitoring post-release:** real-world errors only surface through delayed user reports.

## Checklist Before Completing a Requirement Change

- Are identifier, rationale, and approver recorded for the change?
- Are conditions, exceptions, boundary values, and effective dates clarified?
- Are before-and-after behaviors illustrated with examples?
- Has impact across code, tests, APIs, data, and callers been reviewed?
- Were new tests written before implementation and observed Red for the right reason?
- Were old tests kept, replaced, or removed with clear justification?
- Did the implementation turn Green without breaking unchanged contracts?
- Did refactoring preserve verified behaviors?
- Were appropriate regression, integration, and contract tests executed?
- Is there a clear strategy for migrations and historical data?
- Are docs, metrics, alerts, and release notes updated?
- Does the pull request link to the requirement and describe verification evidence?
- Is there a rollout, monitoring, and rollback plan when risk warrants it?

Managing requirement changes effectively means keeping business decisions, acceptance examples, source code, and tests aligned around a single confirmed contract. Clarify the change, analyze impact, update examples first, observe Red, implement Green, refactor, and run regressions across affected boundaries. When every change is traceable and backed by appropriate evidence, the team can adapt to new requirements while preserving software reliability.
