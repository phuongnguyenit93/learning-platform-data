# Separating Structural Changes from Behavior Changes in Verification Evidence

## Lesson Objectives

After this lesson, you can:

- Explain refactoring as changing internal structure while keeping observable behavior intact under a defined contract.
- Distinguish **behavior-preserving refactoring** from bug fixes, business rule changes, API changes, and data migrations.
- Identify the observable contract of a flow: outputs, exceptions, side effects, ordering, transactions, events, and related runtime guarantees.
- Establish a pre-edit baseline using characterization tests, contract tests, integration tests, traces, and realistic examples.
- Use tests, old-vs-new result comparisons, and dependency reviews to verify that refactoring did not change behavior unintentionally.
- Recognize the limits of evidence: passing tests do not prove all behavior is preserved if test coverage is incomplete.
- Break a structural change into small slices with comparison points and rollback capability.
- Put intentional behavior changes into a separate step with clear requirements, acceptance tests, and approval.
- Handle differences between baseline and new implementation by classifying regressions, old bugs, wrong tests, or requested changes.
- Write review conclusions containing evidence, scope, exceptions, and remaining risks.

## 1. Why Separate Structure from Behavior?

A refactor may rename methods, split one class into several classes, move a method to the proper owner, or replace a chain of conditionals with a policy. These changes can make code easier to understand and maintain without users noticing any different outcome.

In contrast, changing the free-shipping threshold, money rounding rules, coupon application order, or returned error codes is a behavior change. Even editing a single character can have a larger impact than splitting an entire class.

**Refactoring is changing structure while preserving observable behavior.** This definition imposes an evidentiary requirement: before editing, understand which behaviors are protected; after editing, verify those behaviors still hold.

If you mix refactoring and behavior changes in the same step, when tests fail or numbers shift, the team cannot tell whether the cause lies in the new structure or the new rule. When production suffers a regression, rollback and root-cause analysis also become harder.

Separating the two types of changes helps:

- Reviews focus on one question at a time.
- Baseline tests compare before and after directly.
- Old bugs are not accidentally legitimized as required behavior.
- Business changes get their own acceptance criteria.
- Structure can be rolled back without unintentionally reverting an approved policy.
- The team clearly knows what is verification evidence and what is a product decision.

### 1.1. Two different questions

| Question | Structural refactor | Behavior change |
| --- | --- | --- |
| Purpose | Clarify responsibilities, reduce coupling, improve modifiability | Change outputs or rules per requirement |
| Expected result | Behavior under the old contract is preserved | Behavior under the new contract is implemented |
| Primary tests | Characterization, regression, contract, differential | Acceptance tests for new rules and regression |
| Review focus | Were boundaries, dependencies, or semantics unintentionally changed? | Are requirements right, edge cases covered, and changes approved? |
| Accept different outputs? | Only when the difference is proven non-observable or outside the defined contract | Yes, if the difference matches the new requirement |
| Completion criteria | Evidence shows structure changed and behavior is preserved | Evidence shows new behavior works and existing contracts remain safe |

### 1.2. Not every difference is a bug

There are internal changes outside the observable contract, such as renaming local variables or moving private methods. Some systems also have undocumented behavior that callers actively rely on.

Therefore, before saying "behavior is preserved," define the contract scope and check real callers. If a consumer depends on event ordering or exception messages—even if undocumented—changing it can still cause impact.

## 2. Identify Observable Behavior Before Editing

Do not record only return values. One use case can produce multiple observable outcomes.

### 2.1. Types of behavior to verify

| Behavior type | Example | How to verify |
| --- | --- | --- |
| Return values | Totals, statuses, search results | Unit/contract tests |
| Exceptions | Exception types, trigger conditions, error codes | Negative tests and API tests |
| Persisted data | Records, states, timestamps, versions | Integration tests and DB assertions |
| Side effects | Payment calls, emails, event publishing | Boundary fakes/mocks and contract tests |
| Ordering | Commit before publishing events, validate before charging | Interaction/transaction tests |
| Idempotency | Retrying the same request creates no duplicate transactions | Integration/concurrency tests |
| API/schema | Fields, nullability, status codes, event schemas | Contract tests |
| Time | Expiry, timeouts, retry schedules, timezones | Fixed-clock and scheduler tests |
| Performance | Latency, throughput, memory per SLO | Benchmarks/profiling with representative workloads |
| Concurrency | Two concurrent requests do not overwrite wrongly | Concurrency/integration tests |
| Security | Access permissions, audit records, redaction | Security tests and boundary reviews |
| Compatibility | Older clients still parse responses/events | Consumer contract and migration tests |

Not every detail must remain strictly identical. Internal logs can change if not part of an operational contract; however, audit logs, events, or trace fields consumed downstream may be contracts. Clarify explicitly rather than assuming.

### 2.2. Create a contract table

Before refactoring, draft a short table for the use case:

| Input condition | Current behavior | Observation point | Test/evidence |
| --- | --- | --- | --- |
| VIP order with subtotal right at threshold | No discount due to strict greater-than condition | Checkout total | Characterization test |
| Order reaches free-shipping threshold | Shipping fee equals 0 | Breakdown/response | Boundary test |
| Order has taxable amount | Tax rounded using HALF_UP | Invoice total | Unit + invoice integration |
| Input exceeds numeric type bounds | Arithmetic detects overflow | Exception | Negative test |
| Invoice finalized | Snapshot saved in same transaction | Database | Integration test |
| Retry same request | No duplicate invoice/payment created | Database/payment boundary | Idempotency test |

This table is an illustrative example. In a real system, use contracts and behaviors verified from code, tests, docs, callers, and incidents. Do not take this example table as real product business rules.

## 3. Baseline: Evidence Before Changes

A baseline is a reproducible description of behavior and system state prior to refactoring. It is not merely a coverage number.

A useful baseline may include:

- Commit/revision and dependency versions.
- Test commands, profiles, environment, and configuration.
- Which tests were discovered and executed.
- Representative inputs/fixtures and observed outputs.
- Database state, events, and important side effects.
- Confirmed known defects or discrepancies.
- Metrics tied to the problem being solved.
- Unverifiable limitations.

### 3.1. Characterization tests

Characterization tests record existing behavior when specifications are incomplete or implementations carry historical quirks.

For example, a test records that a VIP order with a subtotal of exactly 100,000 VND currently gets no discount because the code uses `subtotal > 100_000`. This test describes current behavior; it does not claim that business rule is right.

Characterization tests keep refactoring from accidentally altering behavior. Later, if the product owner confirms the threshold should include 100,000, we update behavior in a separate step.

### 3.2. Distinguish old behavior from right behavior

Never preserve a bug just because characterization tests recorded it.

When current behavior is found to be wrong:

1. Record the currently running behavior and evidence of the bug.
2. Confirm desired behavior with the business owner.
3. During the refactoring step, preserve current behavior if isolating structural changes is needed.
4. During the behavior-change step, update acceptance tests and implementation per requirements.
5. Document which outputs change, from which version, and how historical data is affected.

If the bug is severe enough to fix immediately, you may prioritize the behavior fix first. In that case, name the work accurately and note that it is not a pure refactor.

### 3.3. When a full baseline cannot be created

In legacy systems, tests may be absent, production data hard to reproduce, or side effects hard to observe.

Never pretend to have complete evidence. Instead:

- Pick a reproducible slice.
- Use logs/traces and sanitized data.
- Write tests at controllable boundaries.
- Document unknown behaviors.
- Add guards or monitoring before high-risk changes.
- Split investigation into a dedicated work item.

Low confidence is a reason to narrow scope or add a safety net, not a reason to ignore risk.

## 4. Running Example: Checkout Total Calculation

Suppose a retail system has these illustrative rules:

- Each line item has a VND unit price and non-negative quantity.
- Subtotal is the sum of unit price times quantity.
- VIP customers get a 5% discount if subtotal is **strictly greater than** 100,000 VND.
- Discount is rounded to the nearest VND using `HALF_UP`.
- Shipping fee is 0 if discounted subtotal is 200,000 VND or higher; otherwise 15,000 VND.
- Illustrative tax is 10% on discounted subtotal plus shipping fee.
- Tax is rounded to the nearest VND using `HALF_UP`.
- Total is taxable amount plus tax.
- Integer math uses exact operations to detect overflow.

This is solely a technical example, not advice or claims about real tax, fee, or sales regulations. Real systems must verify currency units, promotion stacking order, tax bases, rounding modes, and exceptions.

### 4.1. Initial implementation

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

record LineItem(long unitPriceVnd, int quantity) {
    LineItem {
        if (unitPriceVnd < 0 || quantity < 0) {
            throw new IllegalArgumentException("Invalid line item");
        }
    }
}

record Order(List<LineItem> items, boolean vip) {
    Order {
        items = List.copyOf(items);
    }
}

final class CheckoutService {
    long totalVnd(Order order) {
        long subtotal = 0L;

        for (LineItem item : order.items()) {
            long lineTotal = Math.multiplyExact(
                item.unitPriceVnd(),
                item.quantity()
            );
            subtotal = Math.addExact(subtotal, lineTotal);
        }

        long discount = 0L;
        if (order.vip() && subtotal > 100_000L) {
            discount = BigDecimal.valueOf(subtotal)
                .multiply(new BigDecimal("0.05"))
                .setScale(0, RoundingMode.HALF_UP)
                .longValueExact();
        }

        long discountedSubtotal = Math.subtractExact(subtotal, discount);

        long shipping = discountedSubtotal >= 200_000L
            ? 0L
            : 15_000L;

        long taxableAmount = Math.addExact(
            discountedSubtotal,
            shipping
        );

        long tax = BigDecimal.valueOf(taxableAmount)
            .multiply(new BigDecimal("0.10"))
            .setScale(0, RoundingMode.HALF_UP)
            .longValueExact();

        return Math.addExact(taxableAmount, tax);
    }
}
~~~

The method performs several sequential steps: summing line items, determining discount, calculating shipping, computing tax, and summing the total. It is a candidate for examining Long Method or unnamed calculation steps.

However, you must not arbitrarily change `>` to `>=`, alter rates, alter rounding, or change the shipping base during refactoring.

### 4.2. Characterization test for current behavior

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutServiceCharacterizationTest {
    private final CheckoutService service = new CheckoutService();

    private Order oneLine(long amountVnd, boolean vip) {
        return new Order(
            List.of(new LineItem(amountVnd, 1)),
            vip
        );
    }

    @Test
    void vipAtExactlyOneHundredThousandDoesNotReceiveDiscount() {
        assertEquals(126_500L, service.totalVnd(oneLine(100_000L, true)));
    }

    @Test
    void vipAboveOneHundredThousandReceivesDiscount() {
        assertEquals(121_001L, service.totalVnd(oneLine(100_001L, true)));
    }

    @Test
    void nonVipAtFreeShippingThresholdGetsFreeShipping() {
        assertEquals(220_000L, service.totalVnd(oneLine(200_000L, false)));
    }
}
~~~

The results in the test follow the illustrative rules:

- VIP at exactly 100,000: no discount; shipping 15,000; tax 11,500; total 126,500.
- VIP at 100,001: discount 5,000 after rounding; taxable amount 110,001; tax 11,000; total 121,001.
- Non-VIP at 200,000: free shipping; tax 20,000; total 220,000.

The tests record current behavior at important boundaries. They do not yet cover all inputs, overflow, empty lists, exceptions, or invoice persistence integrations.

## 5. Refactor Structure While Preserving Behavior

A safe refactoring step extracts calculation sections into named methods. Preserve:

- Calculation order.
- Strict greater-than condition.
- Free-shipping threshold.
- Rounding mode and scale.
- Tax calculation base.
- Data types and exact arithmetic.
- Observable exceptions from arithmetic.

### 5.1. Implementation after refactoring

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

final class CheckoutService {
    long totalVnd(Order order) {
        long subtotal = calculateSubtotal(order.items());
        long discount = calculateDiscount(order.vip(), subtotal);

        long discountedSubtotal = Math.subtractExact(
            subtotal,
            discount
        );

        long shipping = calculateShipping(discountedSubtotal);
        long taxableAmount = Math.addExact(
            discountedSubtotal,
            shipping
        );

        long tax = calculateTax(taxableAmount);

        return Math.addExact(taxableAmount, tax);
    }

    private long calculateSubtotal(
            java.util.List<LineItem> items
    ) {
        long subtotal = 0L;

        for (LineItem item : items) {
            long lineTotal = Math.multiplyExact(
                item.unitPriceVnd(),
                item.quantity()
            );
            subtotal = Math.addExact(subtotal, lineTotal);
        }

        return subtotal;
    }

    private long calculateDiscount(boolean vip, long subtotal) {
        if (!vip || subtotal <= 100_000L) {
            return 0L;
        }

        return BigDecimal.valueOf(subtotal)
            .multiply(new BigDecimal("0.05"))
            .setScale(0, RoundingMode.HALF_UP)
            .longValueExact();
    }

    private long calculateShipping(long discountedSubtotal) {
        return discountedSubtotal >= 200_000L
            ? 0L
            : 15_000L;
    }

    private long calculateTax(long taxableAmount) {
        return BigDecimal.valueOf(taxableAmount)
            .multiply(new BigDecimal("0.10"))
            .setScale(0, RoundingMode.HALF_UP)
            .longValueExact();
    }
}
~~~

Here the new methods clarify each calculation step without automatically spinning up multiple new policies or modules. That is an intentional choice: extract methods only when naming clarifies the flow without adding pointless indirection.

### 5.2. Comparing old and new behavior

Run the same characterization test suite against the new implementation.

| Input | Old baseline | After refactor | Result |
| --- | ---: | ---: | --- |
| VIP, subtotal 100,000 | 126,500 | 126,500 | Preserved |
| VIP, subtotal 100,001 | 121,001 | 121,001 | Preserved |
| Non-VIP, subtotal 200,000 | 220,000 | 220,000 | Preserved |

The table shows only three representative cases. Concluding behavior preservation requires covering the entire defined contract, not just three examples.

### 5.3. When should you extract a class?

If discount policy has a dedicated owner, changes independently, and is used across multiple use cases, Extract Class or Move Method to a policy can make sense. However, if there is only one small method and no real boundary, adding interfaces/strategies makes code longer without reducing risk.

Before splitting, verify:

- Does the policy have independent semantics?
- Are there other callers?
- Who owns the rule?
- Is dependency direction clear?
- Will moving it change transaction or exception boundaries?
- Can tests prove before/after equivalence?

## 6. Intentional Behavior Changes Are a Separate Step

Suppose the product owner confirms: "VIP customers with subtotal **of 100,000 VND or more** get a 5% discount." This is a business change. The new condition includes the threshold value itself.

Do not call this a pure refactor. Record the requirement, update acceptance tests, and implement it after the structural step has been verified.

### 6.1. Acceptance test for the new rule

~~~java
@Test
void vipAtExactlyOneHundredThousandNowReceivesDiscount() {
    assertEquals(121_000L, service.totalVnd(oneLine(100_000L, true)));
}
~~~

New calculation:

- Subtotal 100,000.
- Discount 5,000.
- Discounted subtotal 95,000.
- Shipping 15,000.
- Taxable amount 110,000.
- Tax 11,000.
- Total 121,000.

The old characterization test at the exact threshold will need to be replaced by the new acceptance test once the requirement is approved. Do not keep two contradictory assertions as if both represent the current contract.

### 6.2. Required evidence for behavior changes

- Requirement with owner and acceptance criteria.
- Tests for below threshold, exact threshold, and above threshold.
- Tests for ineligible customer groups.
- Checks for promotion order and rounding if applicable.
- Checks that invoices/reports use the right version or snapshot.
- Effective date documented if rules change over time.
- Impact assessment on already-created transactions and historical data.

### 6.3. Separating commits or PRs

A review-friendly structure:

1. **PR/commit A — Safety net:** add characterization tests and record baseline.
2. **PR/commit B — Refactor:** change structure without changing behavior.
3. **PR/commit C — Behavior change:** update rules per requirement and acceptance tests.

Three PRs are not always required. Three commits in one PR can work if the release process allows it. What matters is that reviewers can inspect structural diffs separately from behavioral diffs, and rollbacks stay unambiguous.

## 7. Behaviors Most Easily Altered Unintentionally

### 7.1. Order of operations

Computing tax before discount versus after discount yields different results. Extracting code into separate methods must not silently alter order.

### 7.2. Rounding and precision

Small edits can change monetary figures:

- `HALF_UP` becoming `DOWN`.
- Rounding per line instead of on the total.
- Switching `BigDecimal` to `double`.
- Changing scale or currency precision.
- Summing before rounding instead of rounding each part.

Test values right below, on, and above rounding boundaries.

### 7.3. Boundary conditions

`>` vs. `>=`, and `isBefore` vs. `!isAfter` have different semantics. Boundary tests catch unintended shifts better than midpoint values.

### 7.4. Exceptions and validation

Refactoring can make validation run earlier or later, or alter exception types, messages, or throw sites. If callers rely on error codes or status mapping, behavior changed.

Not every internal exception message needs to stay verbatim. However, public error contracts and behaviors relied upon by callers must be checked.

### 7.5. Side effects and transactions

Moving methods across classes can cause:

- Calling the repository before validation instead of after.
- Publishing events before commit.
- Sending emails even when the transaction rolls back.
- Retrying a side effect multiple times.
- Writing audit records at a different time.
- Changing idempotency keys or lock scopes.

This is why return-value tests are insufficient for services with side effects.

### 7.6. Concurrency and timing

A refactor may change object lifecycles, locks, or read/write ordering. Passing single-threaded tests does not prove concurrency behavior is preserved.

If code involves caches, shared mutable state, schedulers, or transaction isolation, test at the appropriate integration level and observe runtime behavior.

## 8. Multiple Layers of Evidence for Evaluating Refactoring

No single test type proves all behavior.

| Evidence | Question answered | Limitation |
| --- | --- | --- |
| Unit test | Do local rules preserve results? | Does not prove wiring or persistence |
| Characterization test | Does new implementation match previously observed behavior? | Protects only recorded inputs |
| Property-based test | Do invariants hold across many inputs? | Invariants may be incomplete or wrong |
| Differential test | Do old and new give identical outputs on an input set? | Requires safe, same-environment, side-effect-free execution |
| Contract test | Do APIs/events preserve schemas and semantics? | Does not cover all integration paths |
| Integration test | Do database, transactions, and adapters work properly? | Does not cover full production topology |
| End-to-end test | Do critical flows work across boundaries? | Slow, hard to localize failures, cannot cover every branch |
| Mutation test | Do tests catch small injected faults? | Does not prove absence of bugs |
| Code review | Are dependencies and responsibilities sound? | Depends on reviewer knowledge and context |
| Runtime telemetry | Is real behavior free of anomalies? | Production data may lack edge cases or be sampled |

### 8.1. Differential testing

If old and new implementations can run on the same inputs, comparing outputs provides strong evidence.

Ensure:

- Inputs are normalized and identical.
- Configuration/policy versions match.
- Side effects are not executed twice.
- Meaningful fields are compared, ignoring random IDs or non-contract timestamps.
- Differences are classified and explained.
- Data covers boundaries and edge cases.

Never charge real payments twice or write duplicate invoices just to compare. For side-effecting systems, use pure calculations, controlled sandboxes/fakes, or controlled snapshots.

### 8.2. Property-based testing

You can add invariants tested across many generated inputs:

- Line totals are computed with exact arithmetic.
- Discount is non-negative and does not exceed subtotal.
- Shipping obeys published thresholds.
- Tax is non-negative.
- Results do not wrap on overflow.
- Identical inputs and policy versions give identical results.

Only use business-confirmed invariants. For instance, "total is always greater than subtotal" can fail under large discounts or free items; never invent invariants just to write property tests.

### 8.3. Tests do not replace structural review

A refactor can pass all existing tests while still introducing:

- Dependency cycles.
- Unowned `common` modules.
- Middle Men merely forwarding calls.
- Internal APIs leaking into public contracts.
- Tests coupled to the new implementation.
- Responsibilities still scattered.

Review must inspect callers, dependency graphs, data ownership, and reasons for change.

## 9. When Tests Fail After Refactoring: Classify Before Fixing

A failing test does not automatically prove the refactor is wrong. Compare against the baseline and understand what the test protects.

| Outcome | Possibility | How to handle |
| --- | --- | --- |
| Tests pass before and after | No discrepancy found within test scope | Continue checking contracts and boundaries |
| Baseline passes, post-refactor fails | Regression or test coupled to internals | Reproduce, read diff, distinguish behavior vs. implementation |
| Baseline fails, post-refactor passes | May have fixed a bug outside refactor scope | Verify whether behavior change was intentional |
| Fails both before and after | Environment error, flaky test, or old bug | Do not blame refactor without evidence |
| Old/new outputs differ | Behavior change or nondeterminism | Classify field by field and check contract |
| Integration fails while unit passes | Wiring, persistence, transaction, or config | Investigate integration boundaries |
| New tests pass while old callers fail | Contract or compatibility changed | Identify consumers and migration path |

Never edit a test to make the pipeline green before understanding why the assertion changed. If the test checks implementation details, rewrite it against the contract; if the test catches a genuine regression, fix the code.

## 10. Evidence-Based Refactoring Workflow

### Step 1 — State the question and scope

Record suspected code smells, classes/modules, callers, and related behaviors. Pick an observable change.

### Step 2 — Identify the contract

List relevant returns, errors, persistence, events, ordering, timing, concurrency, and performance SLOs.

### Step 3 — Gather the baseline

Save revision, test reports, fixtures, outputs, traces, or necessary metrics. Record known bugs and unknowns.

### Step 4 — Build a safety net

Write characterization/contract/integration tests at appropriate boundaries. You do not need to test every private method.

### Step 5 — Choose a small refactoring

For example, Extract Method, Move Method, Extract Class, Introduce Parameter Object, or Replace Conditional with Polymorphism. Choose by root cause, not technique name.

### Step 6 — Change structure

Execute a small slice. Keep conditions, order, rounding, exceptions, and side effects aligned with the baseline unless decided otherwise.

### Step 7 — Run verification

Run relevant tests, compare old/new outputs where possible, and check dependencies and integration boundaries.

### Step 8 — Classify differences

Every difference must map to one category: regression, old bug, wrong test, nondeterminism, or approved behavior change.

### Step 9 — Finalize the refactor

Remove old code paths after verifying callers, DI registrations, reflection, and scheduled jobs no longer use them. Re-measure structural goals.

### Step 10 — Execute behavior changes separately if needed

Write requirements and acceptance tests, and update code, data, and compatibility under a separate plan.

### Step 11 — Record outcomes and residual risks

State clearly which behaviors were checked, which could not be verified, how metrics changed, and who is responsible for monitoring.

## 11. Example Before/After Review Workflow

Suppose a PR is titled "Refactor CheckoutService."

Reviewers should be able to answer:

| Review item | Evidence needed |
| --- | --- |
| Structural problem | Method mixed distinct calculation responsibilities or was hard to test |
| Contract | Discount conditions, shipping, tax, rounding, and overflow rules documented |
| Baseline | Old tests and representative pre-edit results |
| Structural diff | Methods/classes extracted or moved |
| Behavior diff | No changes outside old contract; all differences explained |
| Tests | Relevant characterization, boundary, and integration tests |
| Side effects | Persistence/events/payments/orders unchanged unless intentional |
| Dependencies | Clear dependency direction, no cycles or pointless abstractions |
| Rollback | Can revert structure without unintentionally undoing migrations |
| Conclusion | PASS, NEEDS EVIDENCE, or BEHAVIOR CHANGE REQUIRED |

### 11.1. Sample review conclusion

~~~text
Scope:
- CheckoutService.totalVnd
- Structural extraction of subtotal, discount, shipping and tax calculation

Behavior contract checked:
- VIP threshold remains strict greater-than 100000 VND
- Discount and tax use HALF_UP rounding to whole VND
- Shipping threshold is evaluated after discount
- Exact arithmetic continues to reject overflow

Evidence:
- Characterization tests pass before and after
- Boundary fixtures produce identical totals
- No persistence, event or external payment path is involved in this calculation
- Callers and public return type remain unchanged

Differences:
- No intentional behavior change in this refactor

Limitations:
- Full invoice persistence is verified by a separate integration suite

Decision:
- Structural refactor accepted; discount threshold change requires a separate behavior-change item
~~~

This template helps reviewers see the exact scope of proof. Never write "all behavior unchanged" when only a subset of unit tests was run.

## 12. Separating Structural Changes from Behavior Changes Across Other Code Smells

| Code smell | Structural refactor possible | Behavior change to separate |
| --- | --- | --- |
| Long Method | Extract Method, name steps, keep order and conditions | Changing processing order or dropping a branch |
| Large Class | Extract Class/Move Method by owner, keep API and results | Changing data ownership or cross-module semantics |
| Duplicate Code | Extract Policy/Module if same rule, keep outputs | Unifying two previously distinct rules |
| Feature Envy | Move Method or relocate behavior to data owner | Changing validation or how objects are updated |
| Shotgun Surgery | Centralize rule with same owner, migrate consumers via contract | Changing schemas, versioning policy, or consumer semantics |
| Primitive Obsession | Introduce Value Object/Parameter Object with equivalent mapping | Changing validation, format, units, or ranges |
| Global Data | Encapsulate State/Inject Configuration | Changing lifecycles, defaults, or config scope |
| Repeated Conditionals | Extract Policy/Strategy preserving branches and precedence | Changing priority order or selection rules |
| Dead Code | Delete code after proving no callers remain | Removing an endpoint/feature still used by consumers |
| Temporary Field | Encapsulate state or split object lifecycles | Changing when fields are created, reset, or persisted |

Example: when merging two similar fee calculations, if checkout and invoicing have a rounding difference, first verify whether that is a bug or two distinct contracts. Never use refactoring to silently force two flows into identical outputs.

## 13. Situations Requiring Extra Caution

### 13.1. Public APIs

Renaming methods, fields, or exceptions can break consumers even when internal code is cleaner. Use adapters, deprecation, or versioning when needed. Contract tests must include real consumers.

### 13.2. Persisted data

Refactoring must not silently rewrite historical data. If changing schemas or representations, separate migrations and define backfills, dual-reads/writes, rollbacks, or forward fixes.

### 13.3. Events and messages

Changing publish order, payloads, or delivery semantics can affect consumers. Check outbox/transactions, schema compatibility, retries, and idempotency.

### 13.4. Money and rounding

Do not switch `BigDecimal` to `double`, or alter scale or rounding just to shorten code. Test boundaries and verify currency precision.

### 13.5. Concurrency

Changing `synchronized` blocks, locks, caches, or lifecycles can alter behavior under load. Sequential unit tests are insufficient; use concurrency tests or telemetry commensurate with risk.

### 13.6. Performance and resources

A refactor may introduce extra object allocations, queries, or network calls. If performance is a contract/SLO, measure the same workload before and after. Do not claim behavior is preserved if committed latency/throughput is violated.

### 13.7. Logging and observability

Changing internal log messages may not be user-facing behavior, yet audit fields, trace correlation, or alert rules may have external consumers. Identify observability consumers before deleting fields.

## 14. Completion Criteria and Reporting

A refactor should only be marked complete when sufficient evidence exists for the stated scope.

### 14.1. Checklist

- [ ] Problem statement specifies the smell/risk and scope.
- [ ] Behavior contract is defined.
- [ ] Baseline and pre-edit revision are recorded.
- [ ] Appropriate characterization/contract tests are created or verified.
- [ ] Structural diff contains no unintended behavior changes.
- [ ] Output differences are classified.
- [ ] Relevant side effects, transactions, and error paths are checked.
- [ ] Callers and dependency direction are reviewed.
- [ ] Tests were genuinely discovered and executed.
- [ ] Metrics were measured on the same scope if used for evaluation.
- [ ] Old code was deleted only after verifying no consumers remain.
- [ ] Unverified risks and limitations are documented.
- [ ] Remaining behavior changes are split into separate items.

### 14.2. Three assessment statuses

| Status | Meaning |
| --- | --- |
| **PASS — behavior preserved within stated scope** | Stated contracts have appropriate evidence; no unintended behavior changes observed |
| **NEEDS EVIDENCE** | Tests or observations do not cover a key boundary; more evidence needed before concluding |
| **BEHAVIOR CHANGE REQUIRED/DETECTED** | A behavioral difference exists; requires separate requirements and acceptance tests, or a regression fix |

Avoid using PASS as a mathematical claim that all inputs are equivalent. State the scope and limits of the evidence.

## 15. Common Pitfalls

1. **"Refactoring means tests stay green."** Existing tests might not verify critical behavior.
2. **"Only compare return values."** Side effects, exceptions, ordering, persistence, and events can also be contracts.
3. **"Characterization tests prove current behavior is right."** They only record what currently happens.
4. **"Old bugs must be kept because of the baseline."** Bugs can be fixed, but must be separated as intentional behavior changes.
5. **"Changing a boundary condition is minor cleanup."** That changes boundary conditions and outcomes.
6. **"Extracting a class always preserves behavior."** Constructors, lifecycles, transactions, and dependency wiring can change.
7. **"A small code diff means small risk."** A tiny rounding or authorization change can have massive impact.
8. **"A large code diff means behavior changed."** Moving many methods can preserve contracts if properly verified.
9. **"High coverage proves equivalence."** Coverage does not prove assertions are meaningful.
10. **"Golden masters are the source of truth."** Snapshots can capture bugs, nondeterminism, or unrepresentative data.
11. **"Differential tests can run both implementations in production."** Side effects might execute twice.
12. **"Passing unit tests mean transactions are intact."** Integration tests at the right boundary are needed.
13. **"Exception messages do not matter."** Public error mappings or consumers may rely on them.
14. **"All logs are internal."** Auditing and observability have real consumers.
15. **"Swap BigDecimal for double to keep it simple."** Precision and rounding can change.
16. **"Extracting methods and changing business rules together saves review time."** When failures happen, root causes are obscured.
17. **"One PR must hold the entire migration."** Compatibility can be delivered incrementally.
18. **"No need to check callers if the API is private."** Reflection, framework wiring, and scheduled jobs can call indirectly.
19. **"Delete the old implementation right after adding the new one."** Verify all consumers have switched first.
20. **"No output diff means no behavior diff."** Side effects or concurrency may remain unobserved.
21. **"Refactoring needs no performance checks."** If SLOs or resources are contracts, verify them.
22. **"A failing test after refactoring is definitely a regression."** It might be a bad test, flaky test, or pre-existing bug; classify it.
23. **"Update expectations so tests pass."** Expectations may change only when a behavior change is approved.
24. **"Separate PRs are always mandatory."** Separate commits or review sections can work as long as diffs and evidence remain distinct.
25. **"PASS means zero risk."** PASS applies strictly within the verified scope.

## 16. Practice Exercises

### Scenario A — Extract Method changes order

A method originally validates a coupon, calculates discount, and then calculates tax. After refactoring, tax is computed before discount because calculations were moved into two helpers.

Questions:

1. Is this still a behavior-preserving refactor?
2. Which tests will catch the change?
3. Can the same inputs compare old vs. new outputs?
4. Who confirms the right business order?
5. If the new order is requested, which step should be separated?

### Scenario B — Characterization test captures a bug

Old tests show VIPs at exactly 100,000 get no discount, yet the product owner confirms they should get it.

Questions:

1. Should the old characterization test be kept forever?
2. Which tests protect old behavior during the refactor step?
3. Which tests express the new requirement?
4. How do you review structural diffs separately from behavioral diffs?
5. Should already-created transactions be recalculated?

### Scenario C — Return value unchanged, event changed

After moving a method to another class, the total remains identical, yet `InvoiceIssued` is published before the transaction commits.

Questions:

1. Why are unit tests insufficient?
2. What difference might event consumers observe?
3. Which integration tests verify commit/publish order?
4. Is an outbox needed?
5. Should the review conclusion be PASS or NEEDS EVIDENCE?

### Scenario D — Snapshot differs due to timestamp

Differential tests show old/new outputs differ in auto-generated timestamps while business fields match.

Questions:

1. Is the timestamp part of the contract?
2. Which fields can be normalized during comparison?
3. Should all timestamps be removed from assertions?
4. What if timestamps are used for auditing or ordering?
5. How should differential test limitations be recorded?

### Scenario E — Extracting a class increases latency

After Extract Class, a method queries the repository twice instead of once; unit tests still pass.

Questions:

1. Is this a behavior change or a performance regression?
2. Which SLOs are affected?
3. Which traces/query counts need inspection?
4. Can we preserve the new boundary while batching/fetching data once?
5. When must we roll back or fix forward?

### Scenario F — Public API renamed

A public method is renamed to better reflect the domain. Internal tests pass, yet an older consumer fails to compile.

Questions:

1. Did internal refactoring preserve compatibility?
2. Do we need deprecation, adapters, or versioning?
3. Which contract tests must run?
4. Who confirms consumers have migrated?
5. When can the old API be deleted?

### Capstone Exercise — Evidence Dossier for a Refactor

Pick a smell in a hypothetical system and compile a dossier:

| Field | Evidence to record |
| --- | --- |
| Smell/risk | Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery, or other smell |
| Scope | Classes/modules, callers, and use cases |
| Structural goal | What becomes clearer or less coupled? |
| Behavior contract | Returns, exceptions, side effects, ordering, data, timing, concurrency |
| Baseline | Revision, test report, fixtures, and outputs |
| Known bugs | Known buggy behavior and confirmation source |
| Refactor slice | A structural change independently reviewable |
| Behavior diff | Allowed vs. disallowed differences |
| Test strategy | Characterization, unit, contract, integration, E2E |
| Differential/property | Inputs and fields compared |
| Safety | Migration, flags, rollback, idempotency |
| Result | PASS, NEEDS EVIDENCE, or BEHAVIOR CHANGE REQUIRED |
| Limitations | Which parts remain unverified |
| Next action | Next small step and owner |

Conclude by answering:

1. What evidence shows structure changed as intended?
2. What evidence shows behavior was preserved within the stated scope?
3. Which differences are pre-existing bugs or intentional behavior changes?
4. What remains inconclusive?
5. What criteria permit closing the refactor and opening a separate behavior-change item?

A good dossier allows another reviewer to reproduce how you reached your conclusion, even if they disagree with your refactoring choice.

## Key Takeaways

**Separate structural changes from behavior changes so each conclusion has its own evidence.** Before refactoring, identify observable contracts, baselines, and existing behavior; during refactoring, alter structure slice by slice and verify results, exceptions, side effects, ordering, data, and dependencies; after refactoring, classify every difference. Characterization tests record the status quo rather than legitimizing bugs. When requirements change, write acceptance tests and execute the behavior change separately with an owner and compatibility path. **Conclude behavior is preserved only within the verified scope; state limitations clearly rather than overclaiming.**
