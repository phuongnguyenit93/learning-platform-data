# Adjusting Module Boundaries to Reduce Change Points

## Learning objectives

After this lesson, you will be able to:

- Identify **Shotgun Surgery**: a small business requirement forces editing many locations because the same rule or decision has been duplicated.
- Distinguish **legitimate change fan-out** from Shotgun Surgery; avoid treating every PR touching multiple modules as a code smell.
- Trace duplicate rules, repeated conditions, type mappings, configs, and coordination points that leave a decision without a clear owner.
- Define module boundaries by **business responsibility, data ownership, reason to change, and dependency direction**; avoid dumping everything into a `common` module.
- Practice with a Java 17 example: bring a VAT policy duplicated across checkout, invoice, and reporting into one module with an explicit contract.
- Protect historical data with **policy version snapshots**, preventing old invoices from being recalculated under current rules.
- Verify using characterization tests, contract tests, integration tests, change history, and fan-out/co-change metrics.
- Choose Move Method, Extract Class, Extract Module, Introduce Parameter Object, Strategy, Adapter, or separate boundaries based on evidence.

## 1. What is Shotgun Surgery?

**Shotgun Surgery** occurs when a change to a single business rule or decision forces developers to edit many scattered places. Each edit may be small, yet the developer must find and update every location containing that same knowledge.

For example, a business changes how VAT is rounded. That rule was implemented separately inside:

- Checkout to display the total before placing an order.
- Invoice to finalize and persist the invoice.
- Reporting to aggregate tax amounts.
- Refund to allocate tax amounts during partial refunds.

If each module writes its own conditions and formulas, one requirement can force edits across four places, four test suites, and multiple callers. Missing one place can cause checkout to display one figure while the invoice records another.

**Multiple modified files do not by themselves prove Shotgun Surgery.** An API contract change may require updating server, client, docs, and tests; that is legitimate fan-out when each component fulfills its own responsibility. The smell appears when **the same decision is owned or copied in multiple places**, forcing any change to hunt down and update multiple copies of the same rule.

> **Diagnostic question:** How many places that independently decide a business rule must be updated when that rule changes, and why do all of those places know that detail?

In the Software Design – Design Problem – Code Smell module, we look for signals about responsibility and maintainability, then verify with context, tests, history, and metrics before selecting a refactoring technique.

## 2. Distinguishing Shotgun Surgery from legitimate fan-out

| Scenario | Likely Shotgun Surgery | Likely legitimate fan-out |
| --- | --- | --- |
| VAT change | The same formula is copied across checkout, invoice, and report | One owned policy; invoice saves snapshot, report reads recorded numbers |
| Adding an API field | Each controller maps the same field under its own rule | Server, client, schema, and docs update together for one contract |
| Adding an order status | Multiple modules interpret the same status inconsistently | Each bounded context has its own state machine for distinct responsibilities |
| Renaming a domain concept | Names and conditions are hardcoded in many places | External adapters translate according to separate contracts |
| Adding a report type | Must add the same calculation across multiple renderers | Each renderer has its own formatting and tests while sharing data |
| Changing auth policy | Each controller rewrites the same permission condition | Boundaries need their own tests, while permission decisions have a proper owner |
| Changing event schema | Consumers parse the same schema inconsistently | Producer, consumer, and contract versions update on a coordinated plan |

**The goal is not to make every requirement touch only one module.** The goal is for each decision to have an appropriate owner, while other modules consume explicit contracts.

### 2.1. Three strong signals

1. **One rule, many copies:** the same predicate, formula, or lookup table appears in multiple places.
2. **One change, many edit sites with the same reason:** edit sites do not represent independent responsibilities, merely keeping copies of the same decision in sync.
3. **Bugs from a missed copy:** one module updates while another keeps running the old rule.

### 2.2. Counter-evidence to look for

- Do the modules truly share the same concept and effective time?
- Does any module need a different policy due to a different bounded context?
- Are copies intentional to preserve historical data or snapshots?
- Does an API, schema, or framework require multiple components to update together?
- Would consolidating into one owner create reverse dependencies, circular dependencies, or an oversized shared module?

**Never merge two rules solely because they share the same formula today.** Two rules may both use 10% while belonging to different tax policies, countries, or legal effective periods.

## 3. Why do changes become dispersed?

### 3.1. Duplicated business rules

A condition like:

```java
if (taxable && customerType != EXEMPT) {
    tax = baseAmount * 10 / 100;
}
```

gets copied across multiple services. When the rate or exemption condition changes, each copy must be updated.

### 3.2. Data and behavior split across the wrong boundaries

One module owns the data, yet other modules must know its field structure and apply rules themselves. Whenever the data structure changes, many callers break.

### 3.3. Decisions placed at the calling layer instead of the owner

Controllers, jobs, or reports compute fees, taxes, or statuses themselves instead of calling a clearly responsible policy. Each entry point evolves a slightly different copy.

### 3.4. Repeated configuration and type codes

Modules independently define tax codes, thresholds, multipliers, and mappings. A config change requires searching across many files or environment variables.

### 3.5. Modules depending on each other's internals

One module calls internal helpers of another or queries persistence tables directly. Structural changes drag callers along.

### 3.6. Lack of contracts and ownership

It is unclear who maintains the rule. Each team edits what it sees, fragmenting a business decision along org lines or code history.

### 3.7. Overly generic abstractions without an owner

A `common` module may accumulate tax calculations, fees, invoice formatting, and eligibility checks called by many modules. Without a domain owner and clear contracts, it becomes a dependency magnet without owning the business domain.

## 4. Running example: a VAT rule copied across modules

Suppose a retail application has four modules:

- checkout: generates quotes before customers place orders.
- invoice: finalizes and persists invoices.
- reporting: aggregates tax figures per period.
- refund: handles refunds and allocates tax amounts recorded on the original invoice.

Illustrative rules in this lesson:

- A line item has an SKU code, taxable VND base, and tax category.
- `STANDARD` category carries 10% VAT.
- `EXEMPT` category carries 0 tax.
- Per-line tax is rounded to the nearest VND using `HALF_UP`.
- Total tax is the sum of rounded per-line tax amounts.
- Inputs are non-negative; line IDs and tax categories must be valid.
- When an invoice is finalized, the system saves **the tax amount and policy version** used.
- Historical reporting and refunds rely on **finalized numbers**, rather than recalculating under current rates.

These are hypothetical rules for learning design. Real systems must verify tax laws, taxable scope, historical tax rates, rounding rules, tiered taxes, exemptions, currencies, and retention regulations.

### 4.1. A concrete business change

Suppose regulators require changing tax rounding from round-down to `HALF_UP`, starting on a new effective date.

If the formula lives in four modules, the team must hunt down all copies and update them. Missing reporting or refund corrupts figures.

To verify refactoring safely, split the work into two steps. **Structural step:** move the current formula still using `DOWN` into one policy while preserving exact outputs, then run parity tests between old modules and the new policy. **Business step:** once callers use the shared policy, switch `DOWN` to `HALF_UP` by effective date and update boundary tests on the single owner. The example below shows the final state after both steps; if you are only refactoring, do not change rounding at the same time.

However, **invoices finalized before the effective date must not be recalculated automatically**. This is crucial: consolidating rules for new transactions does not mean erasing historical snapshots.

## 5. Before refactoring: the same rule across many modules

To see the issue, inspect the illustrative Java snippets. The classes live in different packages/modules, yet implement the same decision themselves.

### 5.1. Checkout calculates VAT itself

```java
final class CheckoutTaxCalculator {
    long taxVnd(long taxableBaseVnd, boolean exempt) {
        if (taxableBaseVnd < 0L) {
            throw new IllegalArgumentException("Negative base");
        }
        if (exempt) {
            return 0L;
        }

        return java.math.BigDecimal.valueOf(taxableBaseVnd)
            .multiply(new java.math.BigDecimal("0.10"))
            .setScale(0, java.math.RoundingMode.DOWN)
            .longValueExact();
    }
}
```

### 5.2. Invoice has a near-identical copy

```java
final class InvoiceTaxCalculator {
    long taxVnd(long taxableBaseVnd, boolean exempt) {
        if (taxableBaseVnd < 0L) {
            throw new IllegalArgumentException("Negative base");
        }
        if (exempt) {
            return 0L;
        }

        return java.math.BigDecimal.valueOf(taxableBaseVnd)
            .multiply(new java.math.BigDecimal("0.10"))
            .setScale(0, java.math.RoundingMode.DOWN)
            .longValueExact();
    }
}
```

### 5.3. Reporting recalculates instead of reading finalized values

```java
final class ReportTaxCalculator {
    long taxForRow(long taxableBaseVnd, boolean exempt) {
        if (taxableBaseVnd < 0L) {
            throw new IllegalArgumentException("Negative base");
        }
        if (exempt) {
            return 0L;
        }

        return java.math.BigDecimal.valueOf(taxableBaseVnd)
            .multiply(new java.math.BigDecimal("0.10"))
            .setScale(0, java.math.RoundingMode.DOWN)
            .longValueExact();
    }
}
```

### 5.4. Refund recalculates instead of allocating from the invoice

```java
final class RefundTaxCalculator {
    long taxVnd(long refundedTaxableBaseVnd, boolean exempt) {
        if (refundedTaxableBaseVnd < 0L) {
            throw new IllegalArgumentException("Negative base");
        }
        if (exempt) {
            return 0L;
        }

        return java.math.BigDecimal.valueOf(refundedTaxableBaseVnd)
            .multiply(new java.math.BigDecimal("0.10"))
            .setScale(0, java.math.RoundingMode.DOWN)
            .longValueExact();
    }
}
```

These snippets share the same formula and conditions. Yet reporting and refund have an even deeper business flaw: they recalculate from the current base instead of reading the finalized tax on the original invoice. If the tax rate or rounding rule changes, historical reports and refunds can shift.

### 5.5. What does a rounding-change request entail?

| Location | Work required before refactoring | Omission risk |
| --- | --- | --- |
| Checkout | Change `RoundingMode.DOWN` | Quote disagrees with invoice |
| Invoice | Change the same formula | Finalized amount differs from quote |
| Reporting | Change formula and aggregation | Historical reports get recalculated |
| Refund | Change refund-tax computation | Refunded amount mismatches original invoice |
| Tests | Update multiple separate test suites | Modules end up with conflicting expectations |

The number of modules to edit is not the only problem. **Each module owns a copy of the tax decision**, and some modules evaluate data at the wrong lifecycle point.

## 6. Mapping changes before editing

A helpful diagnostic is mapping from **requirement → rule → implementation site → caller**.

| Requirement | Rule | Where implemented | Affected caller |
| --- | --- | --- | --- |
| Change rounding | VAT rounding rule | Checkout calculator | Checkout endpoint |
| Change rounding | VAT rounding rule | Invoice calculator | Invoice creation |
| Change rounding | VAT rounding rule | Report calculator | Monthly report |
| Change rounding | VAT rounding rule | Refund calculator | Refund workflow |
| Change rate | 10% tax rate | Multiple literals/configs | All modules |
| Change exemption | Exemption conditions | Multiple booleans/conditionals | All modules |

This map raises key questions:

- Should there be one rule owner?
- Must all copies truly behave identically?
- Which module has authority to define the tax policy?
- Which modules only need to consume computed results?
- How must historical data be preserved?

**Do not start by moving all four calculators into `SharedUtils`.** First identify the module responsible for tax policy.

## 7. Defining owners and module boundaries

A sound boundary answers three questions:

1. **Who owns the rule?** Which team/module has authority to update VAT?
2. **Who owns the data?** Who stores rate versions, effective dates, and finalized results?
3. **Who consumes the result?** Which modules compute new figures, and which read historical snapshots?

In our example, assume a `tax-policy` module owns the shared VAT policy for new transactions within the same bounded context.

### 7.1. Boundaries before

```mermaid
flowchart TD
    C["checkout"] --> CC["CheckoutTaxCalculator"]
    I["invoice"] --> IC["InvoiceTaxCalculator"]
    R["reporting"] --> RC["ReportTaxCalculator"]
    F["refund"] --> FC["RefundTaxCalculator"]
    CC --> X1["VAT 10% + rounding copy"]
    IC --> X2["VAT 10% + rounding copy"]
    RC --> X3["VAT 10% + rounding copy"]
    FC --> X4["VAT 10% + rounding copy"]
```

Each module embeds its own copy of the rule.

### 7.2. Boundaries after

```mermaid
flowchart TD
    T["tax-policy module"] --> API["TaxPolicy contract"]
    API --> C["checkout"]
    API --> I["invoice creation"]
    I --> SNAP["Persisted tax snapshot + policy version"]
    SNAP --> R["reporting"]
    SNAP --> F["refund"]
    C --> I
```

Dependency direction:

- `tax-policy` has no reverse dependency on `checkout`, `invoice`, `reporting`, or `refund`.
- `checkout` and `invoice creation` call the tax-calculation contract for new outcomes.
- `invoice` persists the tax snapshot and the policy version used.
- `reporting` aggregates snapshots.
- `refund` allocates from the original invoice's tax and confirmed refund rules.

**Not every module should call `TaxPolicy`.** If a module only reads finalized results, calling the current policy may be wrong.

### 7.3. When should you not create a shared module?

Do not create `tax-policy` just because four formulas look alike. If checkout and invoice belong to two bounded contexts with different laws, ownership, or effective dates, sharing one policy creates false coupling.

Verify:

- Do both business areas share the same `taxable base` definition?
- Do the exact same rate and rounding rule truly apply?
- Are there differences by legal entity, country, transaction type, or effective date?
- Who is authorized to publish policy versions?
- Should there be one shared contract with multiple domain-named policy implementations?

**Sharing code does not prove shared business responsibility.**

## 8. After refactoring: an explicitly typed tax-policy contract

We define types expressing units and intent. Examples use Java 17; public classes live in matching files within the same package.

### 8.1. Tax categories and line inputs

```java
enum TaxCategory {
    STANDARD,
    EXEMPT
}

record TaxLine(
    String lineId,
    long taxableBaseVnd,
    TaxCategory category
) {
    TaxLine {
        if (lineId == null || lineId.isBlank()) {
            throw new IllegalArgumentException("Missing lineId");
        }
        if (taxableBaseVnd < 0L) {
            throw new IllegalArgumentException("Negative tax base");
        }
        if (category == null) {
            throw new IllegalArgumentException("Missing tax category");
        }
    }
}
```

`TaxLine` represents the tax input for one line item. It omits full SKUs, customer details, HTTP requests, or persistence metadata if the policy does not need them.

### 8.2. Versioned tax-rate snapshot

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Objects;

record TaxRateSnapshot(
    String version,
    BigDecimal standardRate,
    LocalDate effectiveFrom
) {
    TaxRateSnapshot {
        if (version == null || version.isBlank()) {
            throw new IllegalArgumentException("Missing version");
        }
        Objects.requireNonNull(standardRate, "standardRate");
        Objects.requireNonNull(effectiveFrom, "effectiveFrom");

        if (standardRate.signum() < 0
                || standardRate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException("Invalid tax rate");
        }
    }
}
```

The snapshot carries a version and effective date so a transaction can record **which policy was used**. In a real system, publication sources, config controls, and version history must be governed per legal requirements.

### 8.3. Per-line results and tax total

```java
record TaxLineResult(String lineId, long taxVnd) {
    TaxLineResult {
        if (lineId == null || lineId.isBlank()) {
            throw new IllegalArgumentException("Missing lineId");
        }
        if (taxVnd < 0L) {
            throw new IllegalArgumentException("Negative tax");
        }
    }
}

record TaxBreakdown(
    java.util.List<TaxLineResult> lines,
    long totalTaxVnd,
    String policyVersion
) {
    TaxBreakdown {
        lines = java.util.List.copyOf(lines);
        if (totalTaxVnd < 0L) {
            throw new IllegalArgumentException("Negative total tax");
        }
        if (policyVersion == null || policyVersion.isBlank()) {
            throw new IllegalArgumentException("Missing policy version");
        }
    }
}
```

The result holds both per-line detail and the total so `invoice` can persist finalized figures and `reporting` can reconcile. In a real system, protect consistency between the total and lines—either compute the total inside a constructor/factory or use an immutable aggregate with stronger invariants.

### 8.4. The TaxPolicy contract

```java
import java.util.List;

interface TaxPolicy {
    TaxBreakdown calculate(
        List<TaxLine> lines,
        TaxRateSnapshot rates
    );
}
```

This contract has one clear purpose: calculate tax for a list of lines under a **specified policy snapshot**.

It does not take `InvoiceRepository`, `HttpRequest`, or `CustomerController`. A pure policy can be tested standalone without forcing the tax module to understand checkout or invoice persistence.

## 9. One place executing the formula: StandardVatPolicy

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class StandardVatPolicy implements TaxPolicy {
    @Override
    public TaxBreakdown calculate(
            List<TaxLine> lines,
            TaxRateSnapshot rates
    ) {
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(rates, "rates");

        if (lines.isEmpty()) {
            throw new IllegalArgumentException("No tax lines");
        }

        List<TaxLineResult> results = new ArrayList<>();
        long total = 0L;

        for (TaxLine line : lines) {
            Objects.requireNonNull(line, "line");

            long tax = switch (line.category()) {
                case EXEMPT -> 0L;
                case STANDARD -> BigDecimal
                    .valueOf(line.taxableBaseVnd())
                    .multiply(rates.standardRate())
                    .setScale(0, RoundingMode.HALF_UP)
                    .longValueExact();
            };

            results.add(new TaxLineResult(line.lineId(), tax));
            total = Math.addExact(total, tax);
        }

        return new TaxBreakdown(
            results,
            total,
            rates.version()
        );
    }
}
```

Key points:

- Exemption and rounding rules live in one owner.
- Tax is calculated and rounded per line, then summed per the example spec.
- `Math.addExact` detects overflow instead of wrapping silently.
- `BigDecimal` performs exact decimal arithmetic, avoiding binary floating-point errors of `double`.
- The result explicitly records the policy version.

**This does not claim all taxes round per line.** If regulations require rounding on the invoice total, the policy must reflect that contract. Changing rounding is a business change; refactoring merely relocates the existing rule.

## 10. Modules consume the contract instead of copying the rule

### 10.1. Checkout calls TaxPolicy to produce quotes

```java
import java.util.List;
import java.util.Objects;

record CheckoutTaxQuote(TaxBreakdown taxBreakdown) {}

final class CheckoutTaxService {
    private final TaxPolicy taxPolicy;
    private final TaxRateSnapshot currentRates;

    CheckoutTaxService(
        TaxPolicy taxPolicy,
        TaxRateSnapshot currentRates
    ) {
        this.taxPolicy = Objects.requireNonNull(taxPolicy);
        this.currentRates = Objects.requireNonNull(currentRates);
    }

    CheckoutTaxQuote quote(List<TaxLine> lines) {
        return new CheckoutTaxQuote(
            taxPolicy.calculate(lines, currentRates)
        );
    }
}
```

Checkout no longer decides 10% VAT or rounding rules. It coordinates inputs and receives outcomes per contract.

### 10.2. Invoice persists the snapshot instead of recalculating

```java
import java.util.List;

record InvoiceTaxSnapshot(
    List<TaxLineResult> lines,
    long totalTaxVnd,
    String policyVersion
) {
    InvoiceTaxSnapshot {
        lines = List.copyOf(lines);
    }

    static InvoiceTaxSnapshot from(TaxBreakdown breakdown) {
        return new InvoiceTaxSnapshot(
            breakdown.lines(),
            breakdown.totalTaxVnd(),
            breakdown.policyVersion()
        );
    }
}
```

When an invoice is finalized, the application persists `InvoiceTaxSnapshot` alongside transaction data within the appropriate transaction boundary. When reading back an invoice, it does not invoke the current `TaxPolicy` to recompute historical taxes.

### 10.3. Reporting aggregates finalized figures

```java
import java.util.List;

final class TaxReportService {
    long totalTaxForInvoices(List<InvoiceTaxSnapshot> invoices) {
        long total = 0L;
        for (InvoiceTaxSnapshot invoice : invoices) {
            total = Math.addExact(total, invoice.totalTaxVnd());
        }
        return total;
    }
}
```

Reporting is responsible for aggregating recorded figures, not owning the VAT formula. If a report needs breakdown by tax category, it can use stored line details.

### 10.4. Refund allocates from the original invoice

Refund should not read current rates to recompute tax for an old transaction. It should use the finalized tax amounts and confirmed refund-allocation rules.

A minimal example:

```java
final class RefundTaxAllocator {
    long taxToRefund(long originalLineTaxVnd, int refundedUnits,
                     int originalUnits) {
        if (originalLineTaxVnd < 0L
                || refundedUnits < 0
                || originalUnits <= 0
                || refundedUnits > originalUnits) {
            throw new IllegalArgumentException("Invalid refund input");
        }

        return java.math.BigDecimal.valueOf(originalLineTaxVnd)
            .multiply(java.math.BigDecimal.valueOf(refundedUnits))
            .divide(
                java.math.BigDecimal.valueOf(originalUnits),
                0,
                java.math.RoundingMode.HALF_UP
            )
            .longValueExact();
    }
}
```

This is an illustrative allocation policy, not a mandatory tax-refund method. Real systems must consider previously refunded quantities, partial returns, discount allocation, cumulative rounding, and invoicing regulations. The learning point is that Refund does not copy the new tax-calculation formula; it uses the original snapshot and a dedicated refund policy with an owner.

## 11. Module boundaries after refactoring

A suggested package/module layout:

```text
tax-policy/
  api/
    TaxPolicy.java
    TaxLine.java
    TaxRateSnapshot.java
    TaxBreakdown.java
    TaxLineResult.java
  internal/
    StandardVatPolicy.java

checkout/
  CheckoutTaxService.java

invoice/
  InvoiceTaxSnapshot.java
  InvoiceCreationService.java

reporting/
  TaxReportService.java

refund/
  RefundTaxAllocator.java
```

This is a suggested layout, not a mandatory structure. In a modular monolith, modules can be Java modules or packages guarded by architecture tests. There is no need to split into microservices just to give a policy one owner.

### 11.1. Dependency direction

- `tax-policy` does not reverse-depend on `checkout`, `invoice`, `reporting`, or `refund`.
- `checkout` depends on the `tax-policy` contract.
- `invoice` receives and persists the result snapshot.
- `reporting` reads snapshots to aggregate.
- `refund` uses original invoice data and the refund policy.
- The composition root selects implementations and configuration versions.

**Never create circular dependencies** like `tax-policy -> invoice -> tax-policy`. If the policy needs invoice data, redefine the input contract or owner; never let the policy module access a consumer's repository.

### 11.2. A shared module needs a real owner

Names like `shared`, `common`, or `utils` do not by themselves establish architectural boundaries. A valuable module needs:

- A team accountable for maintaining its contract.
- Rules with clear business meaning.
- A small, reasonably stable API.
- One-way dependency direction.
- Versioning and config-change policies.
- Contract tests for consumers.
- Historical data and effective-date rules.

If the tax module holds PDF formatters, HTTP logic, invoice queries, and user-permission checks, it becomes a module-level Large Class instead of solving Shotgun Surgery.

## 12. Why Reporting and Refund should not call the current policy

### 12.1. Historical data must preserve values at finalization time

Suppose an invoice was finalized under `VAT-2026-A` at 10%. Later the rule changes to `VAT-2027-B` with a different rate.

If Reporting calls the current policy to recalculate old invoices, prior-period reports shift even though the transactions never changed. That breaks reproducibility and auditability.

### 12.2. Snapshots and policies serve different purposes

- **Policy:** calculates a new transaction under a chosen rule set.
- **Snapshot:** records the result applied to a specific transaction.
- **Reporting:** aggregates snapshots.
- **Refund:** reallocates values based on snapshots and refund rules.

Separating these concepts prevents a current policy update from mutating historical figures.

### 12.3. If historical recalculation is ever needed, it must be an intentional use case

There may be business workflows for invoice adjustments or restating reports. In those cases, you must explicitly specify:

- Whether to use the old or new policy version?
- Whether to create a new adjustment record or modify old data?
- Who is authorized to perform it?
- Are audits and links to the original transaction recorded?
- How are pre- and post-adjustment reports represented?

Never use a shared `calculateTax` function to silently alter history.

## 13. Verifying with JUnit 5

After moving the rule, test the policy, consumers, snapshots, and module contracts. Tests verify not only numbers, but also boundaries.

### 13.1. Policy tests: taxable, exempt, rounding, and overflow

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.Test;

class StandardVatPolicyTest {
    private final TaxPolicy policy = new StandardVatPolicy();

    private final TaxRateSnapshot rates =
        new TaxRateSnapshot(
            "VAT-2026-A",
            new BigDecimal("0.10"),
            LocalDate.of(2026, 1, 1)
        );

    @Test
    void calculatesTaxForStandardLine() {
        TaxBreakdown result = policy.calculate(
            List.of(new TaxLine("L-1", 100_000L, TaxCategory.STANDARD)),
            rates
        );

        assertEquals(10_000L, result.totalTaxVnd());
        assertEquals("VAT-2026-A", result.policyVersion());
    }

    @Test
    void exemptLineHasNoTax() {
        TaxBreakdown result = policy.calculate(
            List.of(new TaxLine("L-2", 100_000L, TaxCategory.EXEMPT)),
            rates
        );

        assertEquals(0L, result.totalTaxVnd());
    }

    @Test
    void roundsHalfUpPerLine() {
        TaxBreakdown result = policy.calculate(
            List.of(new TaxLine("L-3", 105L, TaxCategory.STANDARD)),
            rates
        );

        assertEquals(11L, result.totalTaxVnd());
    }

    @Test
    void rejectsEmptyLinesAndInvalidBase() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.calculate(List.of(), rates)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new TaxLine("L-4", -1L, TaxCategory.STANDARD)
        );
    }

    @Test
    void detectsTotalOverflow() {
        TaxRateSnapshot fullRate =
            new TaxRateSnapshot(
                "VAT-100",
                BigDecimal.ONE,
                LocalDate.of(2026, 1, 1)
            );

        assertThrows(
            ArithmeticException.class,
            () -> policy.calculate(
                List.of(
                    new TaxLine("L-5", Long.MAX_VALUE, TaxCategory.STANDARD),
                    new TaxLine("L-6", 1L, TaxCategory.STANDARD)
                ),
                fullRate
            )
        );
    }
}
```

The rounding test `105 × 10% = 10.5`, rounded `HALF_UP` to 11. This guards the illustrative rule; it does not prove that rounding matches all tax laws.

### 13.2. Checkout test using injected policy

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutTaxServiceTest {
    @Test
    void quoteUsesTheConfiguredPolicyVersion() {
        TaxRateSnapshot rates = new TaxRateSnapshot(
            "VAT-2026-A",
            new BigDecimal("0.10"),
            LocalDate.of(2026, 1, 1)
        );

        CheckoutTaxService service =
            new CheckoutTaxService(new StandardVatPolicy(), rates);

        CheckoutTaxQuote quote = service.quote(
            List.of(
                new TaxLine("L-1", 100_000L, TaxCategory.STANDARD)
            )
        );

        assertEquals(10_000L, quote.taxBreakdown().totalTaxVnd());
        assertEquals(
            "VAT-2026-A",
            quote.taxBreakdown().policyVersion()
        );
    }
}
```

This test proves the service uses the supplied policy and snapshot. It does not prove the production composition root always selects the right version; add integration/configuration tests if multiple environments or tenants exist.

### 13.3. Invoice test preserving historical snapshot

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class InvoiceTaxSnapshotTest {
    @Test
    void snapshotRetainsCalculatedAmountAndPolicyVersion() {
        TaxBreakdown calculated = new TaxBreakdown(
            List.of(new TaxLineResult("L-1", 10_000L)),
            10_000L,
            "VAT-2026-A"
        );

        InvoiceTaxSnapshot snapshot =
            InvoiceTaxSnapshot.from(calculated);

        assertEquals(10_000L, snapshot.totalTaxVnd());
        assertEquals("VAT-2026-A", snapshot.policyVersion());
    }
}
```

In a real system, test serialization/database round trips to prove the snapshot survives persistence and retrieval intact.

### 13.4. Reporting test without calling policy again

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class TaxReportServiceTest {
    @Test
    void aggregatesStoredTaxSnapshots() {
        TaxReportService report = new TaxReportService();

        long total = report.totalTaxForInvoices(
            List.of(
                new InvoiceTaxSnapshot(
                    List.of(new TaxLineResult("A", 10_000L)),
                    10_000L,
                    "VAT-2026-A"
                ),
                new InvoiceTaxSnapshot(
                    List.of(new TaxLineResult("B", 5_000L)),
                    5_000L,
                    "VAT-2026-A"
                )
            )
        );

        assertEquals(15_000L, total);
    }
}
```

Reporting takes no `TaxPolicy`, so it cannot accidentally recalculate under current policy through this service's API. A real system still needs to verify queries and data mappers do not grab a base column and recalculate locally.

### 13.5. Refund test using original tax amount

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RefundTaxAllocatorTest {
    private final RefundTaxAllocator allocator =
        new RefundTaxAllocator();

    @Test
    void allocatesFromOriginalRecordedLineTax() {
        assertEquals(
            5_000L,
            allocator.taxToRefund(10_000L, 1, 2)
        );
    }

    @Test
    void rejectsRefundOutsideOriginalQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> allocator.taxToRefund(10_000L, 3, 2)
        );
    }
}
```

This is a simple allocation example; real tests must cover multiple partial refunds, cumulative refunded quantities, rounding remainders, and accounting-policy conditions.

## 14. Architecture tests and dependency direction

Unit tests verify method outcomes. To curb Shotgun Surgery at the module level, protect **dependency direction and ownership**.

Checks that can be enforced with architecture tests or module build rules:

- `tax-policy` does not import `checkout`, `invoice`, `reporting`, or `refund`.
- Consuming modules depend only on `tax-policy`'s public API, never accessing `internal` packages.
- `reporting` reads stored snapshots rather than calling `TaxPolicy` to recompute old invoices.
- `refund` receives tax data from the original invoice and refund-allocation policy rather than copying VAT.
- No circular dependencies between modules.
- Composition root wires implementations and policy snapshots.
- No other module can mutate the internal config state of the tax policy directly.

Prose expression of architectural rules:

```text
tax-policy -> depends only on Java platform and its own input/output types
checkout   -> may depend on tax-policy API
invoice    -> may persist TaxBreakdown
reporting  -> depends on invoice snapshot/read model
refund     -> depends on original invoice data and refund policy
tax-policy -X-> checkout / invoice / reporting / refund
```

This describes dependency direction, not build-file syntax. It can be enforced via the Java module system, Gradle module dependencies, package visibility, or architecture tests depending on the project.

## 15. Before/after verification using change history

A VAT change is an opportunity to check whether the new boundaries actually reduce edit sites.

### 15.1. Before refactoring

Look in history:

- Did every rate change touch checkout, invoice, and report?
- Did any commit forget one calculator and cause figures to diverge?
- Did refund ever apply current rates to old transactions?
- Did teams copy the formula because nobody knew which module owned it?
- Did a rounding fix break tests across multiple modules because each held its own expectations?

### 15.2. After refactoring

Change scenario for the same policy:

- Update rounding inside `StandardVatPolicy`.
- Update policy tests for boundaries.
- Consumer contract tests confirm they receive the proper `TaxBreakdown`.
- Reporting and refund continue reading persisted snapshots.
- Only update schemas/versions or consumer docs if the public contract actually changed.

**Do not expect every change to touch only one file.** If a contract changes, consumers and contract tests may need updating. The goal is **one owned rule copy**, not eliminating all cross-module changes.

### 15.3. Matrix comparison

| Change | Before | After |
| --- | --- | --- |
| Change VAT rounding for new transactions | Edit checkout, invoice, report, and refund calculators | Edit policy and policy tests; verify consumer contracts |
| Change how snapshots are saved | Multiple modules map fields independently | Invoice owns persistence contract; consumers read snapshot |
| Historical-period report | Risks recalculating using current rate | Aggregates finalized values |
| Partial refund | Risks applying new VAT formula | Allocates from original invoice tax |
| Add a new tax category | Scattered `if/else` chains | Policy owner adds rule; update contracts/tests |
| Change public API schema | Affected consumers must update | Contract consumers still update; this is legitimate fan-out |

## 16. Metrics for detection and tracking

Metrics help prioritize investigation. Never use them as automatic thresholds to mandate refactoring.

| Metric/signal | How to observe | Limitation |
| --- | --- | --- |
| **Change fan-out** | Number of modules/files edited for a single rule request | Legitimate cross-cutting requests still touch many modules |
| **Co-change frequency** | Files frequently appearing together in commits/PRs | Commits may bundle unrelated requirements |
| **Rule duplication count** | Copies of predicate/formula/mapping | Matching syntax does not always mean the same policy |
| **Change propagation depth** | Caller layers needing updates when internal API changes | A public API may intentionally require migration |
| **Divergent behavior defects** | Bugs from modules using different rules | Requires classifying root causes and data |
| **Number of owners** | Teams editing the same decision independently | Multiple contributors are not automatically a problem |
| **Module coupling** | Imports, dependencies, package access, cycles | Dependency count ignores semantics |
| **Test duplication** | Same rule tested/re-implemented in many places | Consumer contract tests remain valuable |
| **Lead time for policy change** | Time from request to accurate rollout everywhere | Affected by reviews, releases, and approvals |
| **Regression rate** | Bugs introduced after rule changes | Must tie back to real root causes |
| **Snapshot/version coverage** | Do transactions record the policy version used? | Does not replace verifying policy correctness |
| **Dependency direction violations** | Internal modules importing consumer implementations | Must account for intentional framework exceptions |

### 16.1. Example of reading metrics

Suppose in the last six tax-policy changes:

- Four required editing three or four modules because the same formula was copied.
- Two left reporting with logic different from checkout.
- One production bug came from refund using current rates instead of the original snapshot.

This is evidence worth investigating. Yet if another change edits tax policy, invoice schema, event consumers, and reports because **a new field was added to the data contract**, that may be legitimate fan-out.

Do not report simplistically "before: 4 modules, after: 1 module" if you omit the consumers and tests that must update to guard contracts.

## 17. Risks when consolidating logic into one module

### 17.1. Shared module turns into a dumping ground

A `common` module can grow to hold every function teams do not know where else to place. It reduces duplicates while increasing:

- Dependencies from many modules into one giant module.
- Teams changing the same API concurrently.
- Risk of wide-reaching breaking changes.
- Blurred ownership boundaries.
- Likelihood of circular dependencies or release bottlenecks.

**Centralizing one decision on the right owner** differs from centralizing every helper into a shared library.

### 17.2. Two bounded contexts do not truly share the same rule

Checkout estimates quote tax; invoice locks tax under issuance-time law; reporting serves accounting; refund follows refund regulations. If each context defines taxable base, timing, or rounding differently, a single policy can distort semantics.

In that case, you may share:

- Value objects representing money/tax rates.
- Pure arithmetic helpers if semantics genuinely match.
- Event/snapshot contracts.

Yet **keep policies separate** when responsibilities and rules differ.

### 17.3. Policy module calls back into consumer repositories

If `tax-policy` queries `InvoiceRepository` or `CheckoutRepository`, dependency direction has inverted. Instead of receiving needed inputs, the policy knows its consumers.

Pass explicit inputs into the policy or put orchestration in the right application service. Never turn a domain policy into a service locator.

### 17.4. Remote services are not automatically better than internal modules

Extracting `tax-policy` into a microservice introduces network latency, timeouts, retries, versioning, availability, and distributed transaction complexity. When you simply need one owner inside a modular monolith, **an internal module with a clean API** can suffice.

Split deployments only when operational, ownership, scaling, or independent-boundary reasons are proven.

### 17.5. Historical data gets recalculated

If you move the formula without saving the version and finalized tax amounts, policy updates can mutate history.

Protect:

- Per-line tax snapshots.
- Finalized tax totals.
- Policy version and effective time.
- Links to the original transaction/invoice.
- Audited adjustment workflows if recalculation is ever needed.

### 17.6. Transactions and concurrency

Tax calculation can be pure, whereas **finalizing an invoice** and saving its snapshot is stateful.

Verify:

- Are snapshot and invoice written in the same appropriate transaction?
- Can policy config change between quoting and finalizing?
- Is the quoted version preserved?
- Could two concurrent requests write two different snapshots?
- Are events emitted before or after commit?
- Could retries create duplicate invoices or duplicate adjustments?

Never assume a call to `TaxPolicy.calculate()` guarantees transaction consistency.

### 17.7. Changing the shared module's API can trigger new fan-out

If `TaxPolicy`'s public API changes frequently, every consumer has to update again. Design a reasonably stable contract using meaningful types, versioning, and without exposing unnecessary internals.

**A central module can still cause Shotgun Surgery** if every small tweak forces many consumers to change signatures or depend on its implementation.

## 18. Refactoring techniques by root cause

| Verified root cause | Technique to consider | What to avoid |
| --- | --- | --- |
| Same rule copied across multiple services | **Extract Class / Extract Policy** | Moving into ownerless `common` |
| Behavior belongs to a single domain object's data | **Move Method** | Pulling cross-module policies or I/O into entities |
| Group of rules has an independent lifecycle/owner | **Extract Module** | Creating modules just to group code without contracts |
| Multiple parameters always travel together | **Introduce Parameter Object** | Objects wrapping primitives without domain meaning |
| Callers depend on concrete implementations | **Extract Interface / Dependency Inversion** | Speculative abstractions with no real need |
| Multiple conditions selecting policies | **Replace Conditional with Polymorphism / Strategy** | Complex hierarchies for a few simple branches |
| Modules only need finalized snapshots | **Persisted Read Model / Snapshot** | Calling current policy to recompute history |
| Two contexts have different rules | **Keep separate policies, share contracts/value types** | Merging logic just because names/formulas match |
| Change is just renaming/formatting at a boundary | **Adapter / Anti-Corruption Layer** | Letting external schemas leak into domain |
| Multiple callers invoke the same orchestration sequence | **Extract Application Service** | Putting all business logic into one giant facade |
| Only one copy exists with no real risk | **Leave as is** | Refactoring with no measurable benefit |

### 18.1. Strategy is not always necessary

If there is only one policy and a short formula, a concrete class or pure function may suffice. Interfaces/Strategy pay off when there are real variants, testing boundaries, or implementations swappable by configuration.

### 18.2. Not all duplicated code should be merged

Two 10% calculations—one computing VAT for a current transaction, the other computing a refund from an invoice snapshot—may only resemble each other syntactically. Merging them into one method with unclear timing and semantics increases business bugs.

### 18.3. The owning module must sit close to the reason to change

If tax rules change for legal reasons, the proper owner needs authority to update policies and release versions. If the rule is purely presentation logic, it may belong in rendering/reporting. Pick modules by **reason to change**, not where code happens to be called today.

## 19. Safe refactoring roadmap

1. **Isolate one representative change.** For example, changing VAT rounding, without tackling all tax types and workflows at once.
2. **Map the copies.** Locate formulas, predicates, literals, configs, and related callers.
3. **Classify semantics.** Confirm the copies share the same rule, base, timing, and rounding.
4. **Identify the owner.** Who has authority to publish policies? Which data belongs to which module?
5. **Write characterization tests.** Lock down current outputs and document existing discrepancies.
6. **Design a small public contract.** Use typed inputs/outputs with clear units and versions.
7. **Extract the policy into its owning module.** Never let the new module reverse-depend on consumers.
8. **Migrate one consumer first.** Compare old vs. new outputs and monitor logs.
9. **Migrate remaining calculation consumers.** Checkout and invoice creation invoke the policy with chosen snapshots/versions.
10. **Protect historical data.** Reporting and refund read finalized snapshots instead of recalculating under new policies.
11. **Inspect the dependency graph.** No cycles, no internal-package imports, no bypassing the owner.
12. **Roll out with compatibility.** If APIs or persisted data are already published, use versioning/adapters/migrations properly.
13. **Re-measure fan-out and defects.** Compare duplicate count, modules edited per same-rule change, defects, and lead time.
14. **Stop once benefits are clear.** Do not keep splitting classes/modules if doing so only adds indirection layers.

### Decision diagram

```mermaid
flowchart TD
    A["One requirement forces edits in many places"] --> B{"Do those places implement the same decision?"}
    B -->|"No"| C["Fan-out may be legitimate; keep boundaries independent"]
    B -->|"Unclear"| D["Read callers, rules, tests, history, and data"]
    D --> B
    B -->|"Yes"| E{"Is there a suitable business owner?"}
    E -->|"No"| F["Define responsibility or keep separate by context"]
    E -->|"Yes"| G["Extract policy/contract to owner"]
    G --> H["Migrate consumers step by step and preserve snapshots"]
    F --> I["Test behavior and dependency direction"]
    C --> I
    H --> I
    I --> J{"Rule no longer duplicated and contracts intact?"}
    J -->|"Yes"| K["Measure fan-out, record stopping point"]
    J -->|"No"| L["Revisit boundaries, semantics, and migration"]
```

The diagram does not force every path to converge on a shared module. When contexts have different policies, keeping them separate can be the right design.

## 20. Relationship to other code smells

| Code smell | Relationship to Shotgun Surgery |
| --- | --- |
| **Duplicate Code** | A rule copied across modules forces changes to update multiple copies |
| **Feature Envy / Misplaced Behavior** | A module reads data and performs decisions belonging to another module |
| **Inappropriate Intimacy** | A module depends on fields or internal structures of another module |
| **Parallel Inheritance Hierarchies** | Adding one variant forces adding matching classes across multiple hierarchies |
| **Repeated Conditionals** | The same conditions rewritten across controllers, services, workers, and reports |
| **Large Class** | A central module absorbing too many rules after mechanical consolidation |
| **Middle Man** | A new forwarding layer created without guarding a real contract |
| **Long Method** | One workflow becoming an orchestrator for every scattered rule |
| **Primitive Obsession** | Status codes, rates, units, and IDs passed as unclear primitives |
| **Data Clumps** | Policy/version/amount parameters always traveling together without becoming a meaningful input |
| **Global Data / Mutable Data** | Shared configuration mutated from many places, producing inconsistent outcomes |
| **Premature Generalization** | Building overly broad frameworks or shared modules before real demand |
| **Dead and Redundant Code** | After centralizing the policy, old calculators can become unused code paths |

Fixing the root cause often reduces several smells at once. Yet merging logic into an omniscient `TaxManager` simply trades Shotgun Surgery for Large Class and Inappropriate Intimacy.

## 21. Common misconceptions

1. **"A requirement touching many modules is Shotgun Surgery."** A contract or cross-cutting feature can have legitimate fan-out.
2. **"Every similar formula belongs in one module."** You must confirm identical semantics, owners, timing, and regulations.
3. **"Creating a `common` module solves it."** A shared module without clear ownership becomes a new coupling bottleneck.
4. **"Reporting should call the current policy so numbers stay fresh."** Historical reports usually require figures finalized at transaction time.
5. **"Refund can recalculate tax using the current rate."** It must rely on the original snapshot and refund rules.
6. **"Consolidating a policy means every module depends on its implementation."** Consumers should depend on clean contracts, never importing internal classes.
7. **"One owning module must hold the entire workflow."** Owning a rule does not mean owning persistence, HTTP, transactions, and presentation.
8. **"High co-change proves duplicated code."** You must inspect content and reasons to change.
9. **"Passing policy unit tests proves every consumer migrated."** Contract/integration tests and dependency checks are still required.
10. **"Splitting into microservices reduces coupling."** It can increase network, timeout, retry, and version coupling.
11. **"The fewer modules edited, the better."** That can produce giant modules or violate bounded contexts.
12. **"Sharing the name `TaxPolicy` means sharing the same policy."** Base definitions, effective dates, rounding, and taxable entities must match.
13. **"Just edit the formula in one place."** Check snapshots, migrations, APIs, and legitimate callers.
14. **"Old calculators can be deleted as soon as the policy is added."** Search callers, DI, reflection, and legacy data first.
15. **"Changing rounding is just refactoring."** Switching `DOWN` to `HALF_UP` changes business behavior; it needs separate requirements and tests.
16. **"Storing a version on the snapshot is enough."** Also persist finalized amounts and rules for reading/reconciling them.
17. **"One shared interface solves every difference."** Bounded contexts may need separate policies and adapters.
18. **"Putting every conditional into Strategy is always better."** A small, stable `switch` can be clearer than a hierarchy.
19. **"Editing many files in one PR is always bad."** A controlled migration may properly update consumers and tests.
20. **"Lower LOC proves Shotgun Surgery was reduced."** Inspect change fan-out and ownership instead.
21. **"An owning module can call back into every repository for data."** That reverses dependencies; accept explicit inputs or orchestrate in an application service.
22. **"All data must be recalculated from current sources."** Finalized transactions generally must preserve historical snapshots.
23. **"No bugs means no smell."** A smell is a risk signal; priority depends on impact and cost.
24. **"Splitting modules is the goal."** The goal is clear responsibility boundaries and safe change.

## 22. Practice exercises

### Scenario A — Repeated VAT formula

Checkout, invoice, and report share the same `STANDARD`/`EXEMPT` condition and VAT formula.

Questions:

1. What evidence shows this is the same rule?
2. Which module has authority to own the policy?
3. Should reporting recalculate or read snapshots?
4. Which tests guard rounding and policy versions?
5. If the modules belong to two countries with different laws, should they share one policy implementation?

**Hint:** do not start with "which class should get the method?"; start with owner, semantics, and effective timing.

### Scenario B — An API change edits many modules

An `OrderPaid` event adds a `paymentMethod` field. The producer, three consumers, schema registry, and docs update together.

Questions:

1. Is this Shotgun Surgery?
2. Do the consumers duplicate logic or simply read one contract?
3. Can schema versions or adapters ease migration?
4. Which compatibility tests are needed?
5. What fan-out is the legitimate cost of a contract change?

**Hint:** distinguish changing a shared contract from duplicating a business decision.

### Scenario C — Repeated order-status rule

Controller, batch job, and message consumer all check `PAID` status before permitting shipment.

Questions:

1. Is this the same invariant?
2. Who owns the transition and validity conditions?
3. Could a `markReadyForShipment` method or domain policy help?
4. Do callers require different permissions?
5. Which tests prove no status-update path bypasses the invariant?

### Scenario D — Bloated `common` module

A `shared-utils` module contains VAT, shipping fees, currency formatting, permission checks, and status mapping.

Questions:

1. Which rules share an owner, and which have different responsibilities?
2. Does `shared-utils` enforce one-way dependencies, or do all modules depend on it?
3. Can domain policies, presentation formatters, and authorization boundaries be separated?
4. How can callers migrate without creating cycles?
5. Which metrics indicate the shared module has become a bottleneck?

### Scenario E — Invoice history shifts under a new policy

Last year's invoices stored taxable base without storing tax amount or policy version. After a VAT change, historical reports show different numbers.

Questions:

1. Is this a duplicate-rule issue, a missing-snapshot issue, or both?
2. Can old results be reconstructed reliably from existing data?
3. What migration or audit is needed before changing the policy?
4. Is silently overwriting old invoices permitted?
5. Which tests prove historical reports stay unchanged after the current policy updates?

### Scenario F — Two contexts with matching formulas but different meanings

Checkout uses estimated VAT for quotes; invoice uses finalized VAT by issuance date. Both multiply base by 10%.

Questions:

1. Are both calculations truly the same policy?
2. Do rate-selection timing and rounding differ?
3. Can arithmetic helpers be shared while keeping separate policies?
4. Which owner issues snapshots for invoices?
5. What could go wrong if both contexts are merged into one service?

### Capstone exercise — Shotgun Surgery diagnostic profile

Pick a business change in a hypothetical system and complete the table:

| Item | Evidence to record |
| --- | --- |
| Change request | One specific rule, decision, or contract |
| Edit sites | Modules, classes, methods, configs, tests, schemas |
| Dispersed rule | Formula, predicate, mapping, or state transition |
| Current owner | Who holds authority and responsibility to maintain the rule? |
| Affected callers | APIs, jobs, event consumers, reports, persistence |
| Legitimate fan-out | Modules changing for distinct contracts/roles |
| Suspicious fan-out | Places merely copying the same decision |
| History | Co-change, missed-update bugs, rollout timing |
| Counter-evidence | Bounded contexts, snapshots, frameworks, public APIs |
| Proposal | Move Method, Extract Policy/Module, Adapter, or keep separate |
| Tests | Characterization, contract, integration, architecture |
| Historical data | Snapshots, versions, migrations, audits |
| Stopping point | Clear owner, un-duplicated rule, consumers keep contracts |

Conclude with one verdict: **CONFIRMED SHOTGUN SURGERY / LEGITIMATE FAN-OUT / NEEDS CONTEXT SPLIT / INSUFFICIENT EVIDENCE**. State at least one risk of over-consolidation and one risk of leaving copies in place.

## Key takeaways

**Shotgun Surgery is not simply a requirement modifying many files; it is a sign that one decision is scattered across many places and each edit must update copies sharing the same responsibility.** Map from requirement to rule, owner, callers, and data; verify semantics truly match; then adjust module boundaries so **one policy has a clear owner, consumers depend on contracts, and historical data stays intact**. Use tests, change history, co-change, and fan-out to verify. Do not merge distinct bounded contexts into one `common` module, and do not force every cross-cutting change to touch only one file. The goal is **reducing edit points caused by duplication without erasing necessary boundaries**.
