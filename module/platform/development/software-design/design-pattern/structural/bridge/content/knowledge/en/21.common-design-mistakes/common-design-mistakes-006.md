# Keeping Duplicated Business Logic Inside Each ConcreteImplementor

In the **Bridge** design pattern, the abstraction describes the high-level operation the client needs, while the implementor executes that operation using a specific technology or backend. A common mistake is placing **business rules** inside each ConcreteImplementor. When there are multiple backends such as HTML, PDF, or remote devices, each implementation class ends up validating conditions, calculating prices, applying discounts, or deciding which data may be exported.

At first, this feels convenient because the renderer already has the data needed to build output. Yet when rules change, the team has to update multiple ConcreteImplementors. Implementations can gradually diverge and produce different results for the exact same business scenario. Bridge separates two dimensions of variation; to preserve that benefit, make **business decisions once on the abstraction or domain service side**, and pass the normalized result to the implementor.

This lesson uses an invoice reporting example. **SalesInvoiceReport** prepares content according to sales rules; **HtmlInvoiceRenderer** and **PdfInvoiceRenderer** merely render the same invoice model into separate formats. This organization keeps calculation rules independent of document export technology.

## 1. Recognizing the Mistake: Each ConcreteImplementor Makes Business Decisions

Suppose the application needs to export invoices to HTML and PDF. Both renderers accept a raw invoice and each perform the following steps:

- Check whether the invoice has line items.
- Determine whether the customer qualifies for a discount.
- Compute the subtotal.
- Compute discount and tax.
- Decide which data lines must be hidden.
- Only then convert the result into HTML or PDF.

Those first steps are business rules. They do not depend on how the document is rendered. If **HtmlInvoiceRenderer** and **PdfInvoiceRenderer** both contain those steps, business logic has been duplicated along the implementation dimension.

For example, the discount rule changes from 5% to 7% for eligible customers. The team must find and update every renderer. If one class is missed, customers can see different totals when exporting the same invoice to two formats.

| Sign in ConcreteImplementor | Why It Is Concerning |
|---|---|
| Computing totals, taxes, or discounts | The renderer is deciding business outcomes |
| Checking view permissions or refund eligibility | Access/business policies are coupled to the output format |
| Determining order or invoice status on its own | The presentation backend is acting on behalf of the domain |
| Repeating the same validation in HTML, PDF, and CSV | One rule has multiple sources of truth |
| Different renderers produce different outcomes for the same data | Rules have drifted across implementors |
| Policy changes force updates to every renderer | The two dimensions of variation are not independent |

Not all duplicated code in renderers is a business-logic mistake. Escaping HTML characters, picking PDF fonts, paginating, or converting coordinate units are implementation details of each backend. Distinguish **deciding what is true according to business rules** from **how that outcome is formatted**.

## 2. Distinguishing Business Rules from Presentation Rules

A helpful test is to ask: if switching from HTML to PDF, is the outcome of this decision allowed to change?

| Decision or Operation | Whose Responsibility? | Reason |
|---|---|---|
| Is the customer eligible for a discount? | Domain/business policy | Independent of format |
| What basis is tax calculated on? | Domain/business policy | Must stay consistent across channels |
| Is an invoice line valid? | Domain validation | Data invariant |
| Does the user have permission to see sensitive fields? | Authorization/application policy | Should not rely on the renderer |
| What is the total after tax? | Domain calculation | Every output must use the same result |
| Which tag is used for HTML headings? | HTML renderer | Format-specific syntax |
| Which font does PDF use and where do page breaks go? | PDF renderer | Backend presentation detail |
| Is color encoded as CSS or PDF color commands? | ConcreteImplementor | Technical difference |
| How are bytes written to a stream or file? | ConcreteImplementor | Output mechanics |

A renderer can contain complex presentation logic. For instance, PDF needs to compute line wrapping or split content across pages; HTML needs responsive tables for screens. That is formatting logic. However, a renderer should not decide whether a customer receives a discount or which transactions are allowed to be exported.

If a rule affects monetary amounts, entitlements, state, or business validity, put it in the domain model, domain service, or corresponding policy. If the rule only decides layout, fonts, syntax, or output encoding, it can belong in ConcreteImplementor.

## 3. Bridge Must Keep Two Dimensions of Change Separate

In this example:

- **Abstraction:** **InvoiceReport** exposes **export()**.
- **Refined Abstraction:** **SalesInvoiceReport** prepares the sales report model according to business rules.
- **Implementor:** **InvoiceRenderer** defines the contract to render an **InvoiceView**.
- **ConcreteImplementor:** **HtmlInvoiceRenderer** and **PdfInvoiceRenderer** convert that same model into different formats.
- **Domain service:** **SalesInvoicePolicy** validates data and computes business values.

**InvoiceReport** holds a reference to **InvoiceRenderer** via composition. Business rules are executed before calling the renderer. Consequently, adding a renderer does not duplicate calculations; changing pricing policy does not require editing individual renderers.

~~~mermaid
classDiagram
    class InvoiceReport {
        <<Abstraction>>
        -InvoiceRenderer renderer
        +export(invoice) String
        #prepareView(invoice) InvoiceView
    }
    class SalesInvoiceReport {
        <<Refined Abstraction>>
        -SalesInvoicePolicy policy
        #prepareView(invoice) InvoiceView
    }
    class InvoiceRenderer {
        <<Implementor>>
        +render(view) String
    }
    class HtmlInvoiceRenderer
    class PdfInvoiceRenderer
    class SalesInvoicePolicy {
        <<Domain Service>>
        +prepare(invoice) InvoiceView
    }
    class InvoiceView {
        +customer
        +rows
        +subtotal
        +discount
        +tax
        +total
    }

    InvoiceReport <|-- SalesInvoiceReport
    InvoiceRenderer <|.. HtmlInvoiceRenderer
    InvoiceRenderer <|.. PdfInvoiceRenderer
    InvoiceReport --> InvoiceRenderer : composition
    SalesInvoiceReport --> SalesInvoicePolicy : business rules
    SalesInvoicePolicy ..> InvoiceView : prepares
    InvoiceRenderer ..> InvoiceView : formats
~~~

The Bridge link remains **InvoiceReport → InvoiceRenderer**. **SalesInvoicePolicy** is a business collaborator; it neither replaces the implementor nor acts as a document export backend.

## 4. Bad Example: The Same Rule Copied Into Every Renderer

The abbreviated snippet below illustrates the mistake. Both renderers apply the same discount policy themselves:

~~~java
final class HtmlInvoiceRenderer {
    String render(Invoice invoice) {
        BigDecimal subtotal = calculateSubtotal(invoice);
        BigDecimal discount = invoice.isEligibleForDiscount()
                ? subtotal.multiply(new BigDecimal("0.05"))
                : BigDecimal.ZERO;
        BigDecimal total = subtotal.subtract(discount);
        return "<p>Total: " + total + "</p>";
    }
}

final class PdfInvoiceRenderer {
    String render(Invoice invoice) {
        BigDecimal subtotal = calculateSubtotal(invoice);
        BigDecimal discount = invoice.isEligibleForDiscount()
                ? subtotal.multiply(new BigDecimal("0.05"))
                : BigDecimal.ZERO;
        BigDecimal total = subtotal.subtract(discount);
        return "PDF TOTAL: " + total;
    }
}
~~~

Both classes may produce matching numbers today. Still, the rule has been duplicated. If one team updates HTML to 7% while PDF stays at 5%, the same invoice yields two different totals. If **CsvInvoiceRenderer** is added, the team must copy validation and calculations a third time.

Extracting a private **calculateSubtotal()** inside each renderer does not solve the issue. The rules must be moved out of the implementation dimension into a single shared business outcome passed across the implementor contract.

## 5. Refactoring: Prepare the Business Model Before Rendering

The refactored design divides work into three parts:

1. **Invoice** holds the raw input data.
2. **SalesInvoicePolicy** validates and calculates under sales rules, producing a normalized **InvoiceView**.
3. **InvoiceRenderer** accepts **InvoiceView** and only formats it into output.

**InvoiceView** is a model tailored for document export. It already holds calculated amounts, visible rows, and titles. Renderers do not need to recalculate or re-decide anything.

### Complete Java Example

The example uses **BigDecimal** for currency and Java 11 or later. The PDF renderer returns illustrative command strings rather than creating a binary PDF file; in a real application, the body would invoke a PDF library.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BridgeBusinessLogicDemo {
    enum CustomerTier {
        STANDARD,
        GOLD
    }

    static final class InvoiceLine {
        final String description;
        final BigDecimal quantity;
        final BigDecimal unitPrice;

        InvoiceLine(
                String description,
                BigDecimal quantity,
                BigDecimal unitPrice) {
            this.description = Objects.requireNonNull(
                    description, "description");
            this.quantity = Objects.requireNonNull(quantity, "quantity");
            this.unitPrice = Objects.requireNonNull(unitPrice, "unitPrice");
        }
    }

    static final class Invoice {
        final String customerName;
        final CustomerTier customerTier;
        final List<InvoiceLine> lines;
        final BigDecimal taxRate;

        Invoice(
                String customerName,
                CustomerTier customerTier,
                List<InvoiceLine> lines,
                BigDecimal taxRate) {
            this.customerName = Objects.requireNonNull(
                    customerName, "customerName");
            this.customerTier = Objects.requireNonNull(
                    customerTier, "customerTier");
            this.lines = Collections.unmodifiableList(
                    new ArrayList<>(lines));
            this.taxRate = Objects.requireNonNull(taxRate, "taxRate");
        }
    }

    static final class InvoiceRow {
        final String description;
        final BigDecimal quantity;
        final BigDecimal unitPrice;
        final BigDecimal lineTotal;

        InvoiceRow(
                String description,
                BigDecimal quantity,
                BigDecimal unitPrice,
                BigDecimal lineTotal) {
            this.description = description;
            this.quantity = quantity;
            this.unitPrice = unitPrice;
            this.lineTotal = lineTotal;
        }
    }

    // Data already validated and computed under business policy.
    static final class InvoiceView {
        final String title;
        final String customerName;
        final List<InvoiceRow> rows;
        final BigDecimal subtotal;
        final BigDecimal discount;
        final BigDecimal tax;
        final BigDecimal total;

        InvoiceView(
                String title,
                String customerName,
                List<InvoiceRow> rows,
                BigDecimal subtotal,
                BigDecimal discount,
                BigDecimal tax,
                BigDecimal total) {
            this.title = title;
            this.customerName = customerName;
            this.rows = Collections.unmodifiableList(
                    new ArrayList<>(rows));
            this.subtotal = subtotal;
            this.discount = discount;
            this.tax = tax;
            this.total = total;
        }
    }

    // Domain service: single source of truth for sales invoice rules.
    static final class SalesInvoicePolicy {
        private static final BigDecimal DISCOUNT_RATE =
                new BigDecimal("0.05");
        private static final BigDecimal ONE = BigDecimal.ONE;
        private static final BigDecimal ZERO = BigDecimal.ZERO;

        InvoiceView prepare(Invoice invoice) {
            Objects.requireNonNull(invoice, "invoice");
            if (invoice.lines.isEmpty()) {
                throw new IllegalArgumentException(
                        "Invoice must contain at least one line");
            }
            if (invoice.taxRate.compareTo(ZERO) < 0
                    || invoice.taxRate.compareTo(ONE) > 0) {
                throw new IllegalArgumentException(
                        "taxRate must be between 0 and 1");
            }

            List<InvoiceRow> rows = new ArrayList<>();
            BigDecimal subtotal = ZERO;

            for (InvoiceLine line : invoice.lines) {
                if (line.quantity.compareTo(ZERO) <= 0) {
                    throw new IllegalArgumentException(
                            "quantity must be positive");
                }
                if (line.unitPrice.compareTo(ZERO) < 0) {
                    throw new IllegalArgumentException(
                            "unitPrice cannot be negative");
                }

                BigDecimal lineTotal = line.quantity
                        .multiply(line.unitPrice)
                        .setScale(2, RoundingMode.HALF_UP);
                subtotal = subtotal.add(lineTotal);
                rows.add(new InvoiceRow(
                        line.description,
                        line.quantity,
                        line.unitPrice,
                        lineTotal));
            }

            boolean discountEligible =
                    invoice.customerTier == CustomerTier.GOLD;
            BigDecimal discount = discountEligible
                    ? subtotal.multiply(DISCOUNT_RATE)
                            .setScale(2, RoundingMode.HALF_UP)
                    : ZERO.setScale(2);
            BigDecimal taxableAmount = subtotal.subtract(discount);
            BigDecimal tax = taxableAmount.multiply(invoice.taxRate)
                    .setScale(2, RoundingMode.HALF_UP);
            BigDecimal total = taxableAmount.add(tax);

            return new InvoiceView(
                    "Sales invoice",
                    invoice.customerName,
                    rows,
                    subtotal.setScale(2, RoundingMode.HALF_UP),
                    discount,
                    tax,
                    total.setScale(2, RoundingMode.HALF_UP));
        }
    }

    // Implementor contract: receives only the prepared model.
    interface InvoiceRenderer {
        String render(InvoiceView view);
    }

    // ConcreteImplementor: HTML syntax and escaping belong to formatting.
    static final class HtmlInvoiceRenderer implements InvoiceRenderer {
        @Override
        public String render(InvoiceView view) {
            StringBuilder html = new StringBuilder();
            html.append("<article><h1>")
                    .append(escape(view.title))
                    .append("</h1><p>")
                    .append(escape(view.customerName))
                    .append("</p><table>");

            for (InvoiceRow row : view.rows) {
                html.append("<tr><td>")
                        .append(escape(row.description))
                        .append("</td><td>")
                        .append(row.quantity.toPlainString())
                        .append("</td><td>")
                        .append(row.lineTotal.toPlainString())
                        .append("</td></tr>");
            }

            html.append("</table><p>Subtotal: ")
                    .append(view.subtotal.toPlainString())
                    .append("</p><p>Discount: ")
                    .append(view.discount.toPlainString())
                    .append("</p><p>Tax: ")
                    .append(view.tax.toPlainString())
                    .append("</p><strong>Total: ")
                    .append(view.total.toPlainString())
                    .append("</strong></article>");
            return html.toString();
        }

        private String escape(String value) {
            return value.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                    .replace("\"", "&quot;")
                    .replace("'", "&#39;");
        }
    }

    // ConcreteImplementor: backend-specific PDF layout and commands.
    static final class PdfInvoiceRenderer implements InvoiceRenderer {
        @Override
        public String render(InvoiceView view) {
            StringBuilder commands = new StringBuilder();
            commands.append("PDF TITLE: ").append(view.title).append("\n");
            commands.append("CUSTOMER: ").append(view.customerName).append("\n");

            for (InvoiceRow row : view.rows) {
                commands.append("ROW: ")
                        .append(row.description).append(" | ")
                        .append(row.quantity.toPlainString()).append(" | ")
                        .append(row.lineTotal.toPlainString()).append("\n");
            }

            commands.append("SUBTOTAL: ")
                    .append(view.subtotal.toPlainString()).append("\n");
            commands.append("DISCOUNT: ")
                    .append(view.discount.toPlainString()).append("\n");
            commands.append("TAX: ")
                    .append(view.tax.toPlainString()).append("\n");
            commands.append("TOTAL: ")
                    .append(view.total.toPlainString());
            return commands.toString();
        }
    }

    // Abstraction: coordinates policy and delegates presentation to Renderer.
    abstract static class InvoiceReport {
        protected final InvoiceRenderer renderer;

        InvoiceReport(InvoiceRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected abstract InvoiceView prepareView(Invoice invoice);

        public final String export(Invoice invoice) {
            InvoiceView view = prepareView(invoice);
            return renderer.render(view);
        }
    }

    // Refined Abstraction: applies sales invoice policy.
    static final class SalesInvoiceReport extends InvoiceReport {
        private final SalesInvoicePolicy policy;

        SalesInvoiceReport(
                InvoiceRenderer renderer,
                SalesInvoicePolicy policy) {
            super(renderer);
            this.policy = Objects.requireNonNull(policy, "policy");
        }

        @Override
        protected InvoiceView prepareView(Invoice invoice) {
            return policy.prepare(invoice);
        }
    }

    public static void main(String[] args) {
        Invoice invoice = new Invoice(
                "Minh An Company",
                CustomerTier.GOLD,
                List.of(
                        new InvoiceLine(
                                "Office desk",
                                new BigDecimal("2"),
                                new BigDecimal("1500000")),
                        new InvoiceLine(
                                "Office chair",
                                new BigDecimal("4"),
                                new BigDecimal("750000"))),
                new BigDecimal("0.10"));

        SalesInvoicePolicy policy = new SalesInvoicePolicy();

        InvoiceReport htmlReport = new SalesInvoiceReport(
                new HtmlInvoiceRenderer(), policy);
        InvoiceReport pdfReport = new SalesInvoiceReport(
                new PdfInvoiceRenderer(), policy);

        System.out.println(htmlReport.export(invoice));
        System.out.println(pdfReport.export(invoice));
    }
}
~~~

In a real application, **SalesInvoicePolicy** should be a domain service or policy managed by the business layer. The example places it alongside the report class to illustrate the call flow; that does not mean renderers are permitted to own it.

## 6. What Changed After Refactoring?

Both renderers receive the same **InvoiceView** type. They no longer accept raw data and independently decide discount rates, taxes, or validity.

| Before Refactoring | After Refactoring |
|---|---|
| HTML computes subtotal, discount, and tax itself | **SalesInvoicePolicy** computes them once |
| PDF recalculates those values itself | PDF receives normalized values |
| Each renderer checks customer eligibility itself | Business policy decides eligibility |
| Adding CSV requires copying calculation logic | CSV only needs to implement **InvoiceRenderer** |
| Updating policy requires hunting across all backends | Update the domain policy in one source |
| Same invoice can export with different outcomes | Every renderer uses the same **InvoiceView** |

Renderers may still format currency by locale, pick fonts, align text, paginate, or escape strings according to format rules. However, renderers do not recompute monetary amounts or decide whether a customer receives a discount.

## 7. Which Rules Belong in the Abstraction vs. a Domain Service?

Not every business rule has to be written directly inside the abstraction class. Bridge defines the link between abstraction and implementor; it does not demand that the abstraction contain the entire domain model.

You can structure roles as follows:

- **Abstraction** coordinates high-level operations and decides when to call the implementor.
- **Refined Abstraction** specializes the workflow for one business case.
- **Domain entity/value object** enforces invariants belonging to that data itself.
- **Domain service or policy** executes business rules spanning multiple objects.
- **Implementor** translates already-decided outcomes into a specific technology.

In the example, **SalesInvoiceReport** coordinates **SalesInvoicePolicy** and then calls **InvoiceRenderer**. If pricing rules belong to the invoice domain, the policy can move to the domain package while the report simply invokes it. What matters is not duplicating those rules across renderers.

## 8. When Is Logic Inside ConcreteImplementor Appropriate?

Not every conditional inside a ConcreteImplementor is business logic. Some logic belongs there because only the backend understands it:

- Selecting fonts available in the PDF environment.
- Converting RGB colors into the graphics library's color representation.
- Splitting content into pages based on paper size.
- Escaping special characters in HTML.
- Encoding images or compressing data according to format.
- Batching commands to reduce round trips.
- Translating SDK exceptions into implementor contract errors.

Some cases sit on the boundary and require analysis. For instance, a legal regulation requiring a tax line on an invoice is a business rule. Whether that tax line sits on the first or last page is a presentation rule. If a format cannot support a required field, the renderer must report a capability error rather than silently dropping the field and producing wrong business output.

A useful test:

1. If swapping backends requires this decision to stay identical, it usually belongs in the domain or abstraction.
2. If the decision exists only because of a backend's API, format, or technical limitation, it usually belongs in ConcreteImplementor.
3. If both factors apply, separate the business decision from technical conversion and rendering.

## 9. Consequences of Keeping Business Logic in Each ConcreteImplementor

### Rule Drift

Each renderer may end up using a slightly different version of a rule. Differences sometimes do not show up immediately, surfacing only for a specific customer segment, data type, or edge case.

### Harder Testing

To test a discount rule, the team must instantiate an HTML or PDF renderer and parse formatted output. A business test becomes coupled to output formatting details. Once the policy is separated, calculations can be tested directly against input data and **InvoiceView**.

### Higher Cost to Add Backends

Adding CSV, XML, or a JSON API no longer just adds a new presentation class; it also entails copying all the business rules already embedded inside existing renderers.

### Mass Edits on Business Changes

A tax or access-control change can force updates across many backend classes, raising the risk of omissions and merge conflicts when separate teams maintain different renderers.

### Unsafe Implementor Swapping

Bridge allows swapping renderers. Yet if each renderer decides business rules on its own, switching backends can alter the result for the same request. At that point, the implementor contract no longer preserves consistent semantics across concrete implementations.

## 10. Testing to Keep Business Logic Out of Renderers

Split tests by responsibility:

| Test Group | What It Verifies | Example |
|---|---|---|
| Domain policy test | Business rules and invariants | Eligible customers receive the right discount rate; tax rounds properly |
| Renderer test | Rendering of a normalized model | HTML escapes characters; PDF builds proper layout |
| Bridge contract test | Renderers obey the implementor contract | Every renderer accepts **InvoiceView** and returns valid output |
| Integration test | End-to-end flow from report through policy to renderer | Same invoice exported via HTML and PDF |

A useful check is preparing a fixed **InvoiceView** and passing it to every renderer. Then verify that business figures in the output stay intact: subtotal, discount, tax, and total are never recalculated or altered by the renderer.

You can add tests ensuring renderers do not accept raw **Invoice**. This uses types to clarify the boundary: the implementor only accepts a prepared model. Still, types do not replace logic reviews; a renderer could still recompute figures if someone deliberately wrote it to do so.

## 11. Refactoring Procedure When Duplicated Business Logic Is Found

1. **Find duplicated logic:** compare ConcreteImplementors and highlight identical validations, calculations, access checks, or business decisions.
2. **Classify:** separate business rules from format conversion, layout, and backend API code.
3. **Choose the rule owner:** domain entity, domain service, policy, or refined abstraction depending on business scope.
4. **Create a neutral result model:** define an immutable DTO or view model carrying applied decisions.
5. **Narrow the implementor contract:** require ConcreteImplementors to accept the normalized model instead of raw data when that is the right boundary.
6. **Migrate each renderer:** remove business calculations and validation, keeping only backend presentation logic.
7. **Compare outputs:** use identical inputs to verify HTML, PDF, and other backends preserve identical business semantics.
8. **Add protective tests:** test the policy once and test presentation separately for each renderer.

Do not move a large block of code into a generic **CommonHelper** class without defining a clear responsibility. A helper lacking clear domain semantics merely relocates duplication. Name classes and APIs after real rules, such as **SalesInvoicePolicy**, **TaxCalculator**, or **AccessPolicy**.

## 12. Common Related Mistakes

- **Putting the entire domain into a BaseRenderer.** This may reduce duplication yet still leaves business logic inside the implementation hierarchy. Separate domain services from renderers.
- **Creating an overly generic shared helper.** **CommonUtil.calculate()** does not convey which rule runs or who owns it. Use domain-meaningful names.
- **Letting renderers filter data by permission.** One backend might forget to filter and leak sensitive fields. Apply authorization before building the view model.
- **Recalculating values inside the renderer "just to be safe."** Recalculating creates two sources of truth. Validate normalized data at the proper boundary.
- **Letting each renderer choose rounding rules.** Currency rounding belongs to business rules; number formatting and separators belong to presentation.
- **Putting formatting details into the domain policy.** A policy should not return HTML tags or PDF commands. It should produce neutral data.
- **Assuming every renderer has identical capabilities.** If a backend lacks support for a required field, model the capability or report an explicit error; never silently alter business behavior.

## 13. Self-Check

**Scenario A:** Both **HtmlInvoiceRenderer** and **PdfInvoiceRenderer** compute a 10% tax before generating output. When tax changes to 12%, where should the change happen?

**Hint:** Tax rules belong in the domain policy or domain service. Renderers receive the computed tax amount and only format it.

**Scenario B:** PDF needs to split an invoice across multiple pages, while HTML renders on one scrolling page. Should pagination logic move to the domain service?

**Hint:** No. Pagination based on paper size is a PDF presentation detail. The domain service only needs to provide complete, consistent business data.

**Scenario C:** A user lacks permission to view cost prices. HTML hides that column while PDF still displays it. Where is the bug?

**Hint:** This is an authorization or business data preparation bug, which should not be left for each renderer to decide. Filter or build the view model according to permissions before invoking the implementor.

**Scenario D:** Adding **CsvInvoiceRenderer** forces the team to copy the discount calculation function from PDF. Which design smell is appearing?

**Hint:** Business logic is trapped inside ConcreteImplementors. Extract the discount policy into a shared source and let CSV simply convert **InvoiceView** into CSV.

**Scenario E:** The PDF renderer needs to convert hex colors into its library's proprietary color codes. Should this move into the domain policy?

**Hint:** No. That is a backend-dependent technical conversion, so it belongs in `PdfRenderer` or a PDF library adapter.

When using Bridge, ensure each ConcreteImplementor fulfills the same contract semantics in its backend's own way. Decisions about permissions, eligibility, calculations, and business state belong in the domain or on the abstraction side before delegation. When every renderer receives the same normalized result model, adding or swapping backends will never alter business rules.
