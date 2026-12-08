# Designing Error Contracts for Invalid Parameters or Unsupported Products

## 1. Why Does Abstract Factory Need a Clear Error Contract?

**Abstract Factory** provides an interface for creating **a family of related products** without requiring client code to know the concrete implementation classes. In practice, two questions come up immediately when designing the interface:

1. What happens if a caller passes **invalid parameters**, such as a misspelled format name, an empty title, or negative chart values?
2. What happens if a caller requests **a product that the selected factory family does not support**, such as trying to create a chart from a plain-text-only factory?

Without a predefined contract, concrete factories easily diverge in how they handle failures: one returns `null`, another silently falls back to a different format, and another throws a generic `RuntimeException`. As a result, clients must guess what kind of error occurred and might keep running with a product from the wrong family.

In the **Interface Design** chapter, the goal goes beyond naming `createTextRenderer()` or `createChartRenderer()`. A solid interface also publishes **valid inputs, guaranteed products, optional capabilities, and failure reporting rules**. Those decisions ensure every concrete factory honors the same contract.

Running example: a report-exporting application with two hypothetical formats:

- **HTML** supports `TextRenderer` and `ChartRenderer`.
- **Plain Text** supports `TextRenderer` but, per this example's product requirements, **does not support charts**.

Plain text can technically render charts using ASCII characters. In this lesson, the product team intentionally **does not provide that feature**, to clarify that *unsupported product* is an application contract decision rather than an absolute limitation of the format.

## 2. Distinguishing Three Commonly Confused Error Categories

| Situation | Example | Error kind and expected response |
| --- | --- | --- |
| **Invalid parameter or configuration** | `format=htlm`, blank title, negative chart values | `InvalidParameterException`: pinpoints the bad parameter and how to fix it |
| **Request for an unsupported product** | `PlainTextFactory.createChartRenderer()` | `UnsupportedProductException`: states the factory family and unsupported product |
| **Operational error using a created product** | File write failure, network drop, disk full | I/O, SDK, or operational error; do not conflate with the two contract errors above |

The distinction dictates how callers respond:

- **Invalid parameter:** the caller fixes the input data or configuration.
- **Unsupported product:** the caller picks another family, adjusts requirements, or omits that feature.
- **Operational error:** may call for retrying, investigating infrastructure, or reclaiming resources depending on context.

For instance, `format=htlm` is **not** a supported format that lacks charts; it is an **invalid factory selection**. Conversely, `format=plain-text` is a valid value, but requesting `chart` exceeds the declared capabilities of that product family.

### Contract Conventions Worth Stating Explicitly

| Condition | Guarantee |
| --- | --- |
| Required input is `null`, blank, or out of range | Throw a specific parameter error; never silently auto-correct |
| Selecting a variant name not in the valid set | Throw a configuration/selection error listing valid choices |
| Valid variant selected, but requested product is unsupported | Throw an unsupported error naming both variant and product |
| Creating a supported product succeeds | Return a non-null object conforming to the abstract product |
| Connection or write failure occurs after creation | Report an appropriate operational error; do not mislabel it as “unsupported” |
| Client does not request an optional capability | Do not create that optional product merely to probe existence |

**Never use `null` as a default return for “unsupported.”** If a client forgets a `null` check, it hits a `NullPointerException` far away from the root cause. Neither should `PlainTextFactory` silently return an `HtmlChartRenderer`: that breaks product family consistency.

## 3. Designing a Capability Contract Before Creating Products

An interface with `createChartRenderer()` naturally leads callers to expect every factory can produce a chart. When not every family supports it, make that rule a **published** part of the contract.

One option is providing a *capability query* alongside a clear error when an unsupported product is requested:

```java
enum ProductKind {
    TEXT, CHART
}

interface DocumentFactory {
    boolean supports(ProductKind product);
    TextRenderer createTextRenderer();
    ChartRenderer createChartRenderer();
}
```

Accompanying rules:

1. `supports(TEXT)` and `supports(CHART)` answer based on **declared** capabilities, without performing file writes or network calls.
2. If `supports(X) == true`, `createX()` must create a valid product or report a genuine initialization/operational error; it **must not contradictorily report “unsupported.”**
3. If `supports(X) == false`, calling `createX()` must consistently end with an identifiable `UnsupportedProductException`.
4. Support must be decided at the **product type and format** level. A call rejected due to invalid data is still a **parameter error**, even if the factory supports that product type.
5. When creating multiple components for a report, the client should check required capabilities **before performing operations with side effects**.

```mermaid
flowchart TD
    INPUT["Receive format and product request"] --> VALIDATE{"Parameters valid?"}
    VALIDATE -->|No| BAD["InvalidParameterException"]
    VALIDATE -->|Yes| FACTORY["Select concrete factory"]
    FACTORY --> SUPPORT{"Factory supports product?"}
    SUPPORT -->|No| UNSUPPORTED["UnsupportedProductException"]
    SUPPORT -->|Yes| CREATE["createProduct()"]
    CREATE --> RESULT{"Creation succeeded?"}
    RESULT -->|Yes| PRODUCT["Return non-null abstract product"]
    RESULT -->|Operational failure| FAILURE["Separate initialization or I/O error"]
```

**Important note:** `supports` reflects **contractual capability**, not a promise that external services are always reachable. For instance, a factory supporting notification delivery can still hit a network failure when sending; that does not mean `supports(NOTIFICATION)` should return `false`.

## 4. Java 17 Example: Explicit Error Reporting, No Silent Fallbacks

The code below places all types into a single file `FactoryErrorContractDemo.java`. It is a pedagogical example compilable with JDK 17 using no external libraries. `HtmlFactory` provides both text and chart renderers; `PlainTextFactory` provides only the text renderer.

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class FactoryErrorContractDemo {

    private FactoryErrorContractDemo() {}

    enum Format {
        HTML, PLAIN_TEXT;

        static Format parse(String raw) {
            if (raw == null || raw.isBlank()) {
                throw new InvalidParameterException(
                    "format", "phải là html hoặc plain-text"
                );
            }
            return switch (raw.strip().toLowerCase(Locale.ROOT)) {
                case "html" -> HTML;
                case "plain-text" -> PLAIN_TEXT;
                default -> throw new InvalidParameterException(
                    "format", "không nhận '" + raw
                        + "'; chỉ nhận html hoặc plain-text"
                );
            };
        }
    }

    enum ProductKind {
        TEXT, CHART
    }

    // Error caused by an invalid choice or invalid input data.
    static final class InvalidParameterException
            extends IllegalArgumentException {
        private final String parameter;

        InvalidParameterException(String parameter, String detail) {
            super("Tham số '" + parameter + "': " + detail);
            this.parameter = parameter;
        }

        String parameter() {
            return parameter;
        }
    }

    // Error caused by a valid factory not providing the requested product type.
    static final class UnsupportedProductException
            extends UnsupportedOperationException {
        private final Format format;
        private final ProductKind product;

        UnsupportedProductException(Format format, ProductKind product) {
            super("Định dạng " + format
                + " không hỗ trợ sản phẩm " + product);
            this.format = format;
            this.product = product;
        }

        Format format() {
            return format;
        }

        ProductKind product() {
            return product;
        }
    }

    // Abstract products.
    interface TextRenderer {
        String render(String text);
    }

    interface ChartRenderer {
        String render(List<Integer> percentages);
    }

    // Abstract factory and shared error contract.
    interface DocumentFactory {
        Format format();
        boolean supports(ProductKind product);
        TextRenderer createTextRenderer();
        ChartRenderer createChartRenderer();

        default void require(ProductKind product) {
            if (product == null) {
                throw new InvalidParameterException(
                    "product", "không được null"
                );
            }
            if (!supports(product)) {
                throw new UnsupportedProductException(format(), product);
            }
        }
    }

    // Two validation helpers concerned solely with input data.
    static void validateTitle(String title) {
        if (title == null || title.isBlank()) {
            throw new InvalidParameterException(
                "title", "không được rỗng"
            );
        }
    }

    static void validatePercentages(List<Integer> values) {
        if (values == null || values.isEmpty()) {
            throw new InvalidParameterException(
                "percentages", "cần ít nhất một giá trị"
            );
        }
        for (Integer value : values) {
            if (value == null || value < 0 || value > 100) {
                throw new InvalidParameterException(
                    "percentages",
                    "mọi phần tử phải là số nguyên trong [0, 100]"
                );
            }
        }
    }

    // Concrete HTML factory: supports both text and charts.
    static final class HtmlFactory implements DocumentFactory {

        @Override
        public Format format() {
            return Format.HTML;
        }

        @Override
        public boolean supports(ProductKind product) {
            return product == ProductKind.TEXT
                || product == ProductKind.CHART;
        }

        @Override
        public TextRenderer createTextRenderer() {
            return text -> "<h1>" + escapeHtml(text) + "</h1>";
        }

        @Override
        public ChartRenderer createChartRenderer() {
            return values -> {
                validatePercentages(values);
                StringBuilder html = new StringBuilder("<section>");
                for (int value : values) {
                    html.append("<div><meter min=\"0\" max=\"100\" value=\"")
                        .append(value)
                        .append("\">")
                        .append(value)
                        .append("</meter></div>");
                }
                return html.append("</section>").toString();
            };
        }

        private static String escapeHtml(String text) {
            return text.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;");
        }
    }

    // Concrete Plain Text factory: does not supply ChartRenderer.
    static final class PlainTextFactory implements DocumentFactory {

        @Override
        public Format format() {
            return Format.PLAIN_TEXT;
        }

        @Override
        public boolean supports(ProductKind product) {
            return product == ProductKind.TEXT;
        }

        @Override
        public TextRenderer createTextRenderer() {
            return text -> "TIEU DE: " + text;
        }

        @Override
        public ChartRenderer createChartRenderer() {
            // Consistent with supports(CHART) == false.
            throw new UnsupportedProductException(
                format(), ProductKind.CHART
            );
        }
    }

    record ReportRequest(
        String title,
        boolean includeChart,
        List<Integer> percentages
    ) {}

    // Client uses abstractions; checks errors before producing content.
    static final class ReportService {
        private final DocumentFactory factory;

        ReportService(DocumentFactory factory) {
            this.factory = Objects.requireNonNull(factory, "factory");
        }

        String render(ReportRequest request) {
            if (request == null) {
                throw new InvalidParameterException(
                    "request", "không được null"
                );
            }
            validateTitle(request.title());

            if (request.includeChart()) {
                validatePercentages(request.percentages());
            }

            // Preflight check for all products to be used.
            factory.require(ProductKind.TEXT);
            if (request.includeChart()) {
                factory.require(ProductKind.CHART);
            }

            // Create renderers only after validation succeeds.
            String text = factory.createTextRenderer()
                .render(request.title());

            if (!request.includeChart()) {
                return text;
            }

            String chart = factory.createChartRenderer()
                .render(request.percentages());
            return text + System.lineSeparator() + chart;
        }
    }

    public static void main(String[] args) {
        try {
            if (args.length > 2) {
                throw new InvalidParameterException(
                    "args",
                    "cú pháp: java FactoryErrorContractDemo "
                        + "[html|plain-text] [text|chart]"
                );
            }

            String rawFormat = args.length >= 1 ? args[0] : "html";
            String rawMode = args.length == 2 ? args[1] : "text";
            Format format = Format.parse(rawFormat);

            boolean includeChart = switch (
                    rawMode.strip().toLowerCase(Locale.ROOT)) {
                case "text" -> false;
                case "chart" -> true;
                default -> throw new InvalidParameterException(
                    "product",
                    "chỉ nhận text hoặc chart; nhận '" + rawMode + "'"
                );
            };

            DocumentFactory factory = switch (format) {
                case HTML -> new HtmlFactory();
                case PLAIN_TEXT -> new PlainTextFactory();
            };

            ReportRequest report = new ReportRequest(
                "Báo cáo tháng", includeChart, List.of(30, 65, 45)
            );
            System.out.println(
                new ReportService(factory).render(report)
            );
        } catch (InvalidParameterException ex) {
            System.err.println("[INVALID_PARAMETER] " + ex.getMessage());
            System.exit(2);
        } catch (UnsupportedProductException ex) {
            System.err.println("[UNSUPPORTED_PRODUCT] " + ex.getMessage());
            System.exit(3);
        }
    }
}
```

### Running the Scenarios

Compile:

```bash
javac -encoding UTF-8 FactoryErrorContractDemo.java
```

Success with HTML and chart:

```bash
java FactoryErrorContractDemo html chart
```

The output contains the heading `<h1>Báo cáo tháng</h1>` and a `<section>` with three `<meter>` elements having values 30, 65, and 45.

Success with Plain Text requesting text only:

```bash
java FactoryErrorContractDemo plain-text text
```

```text
TIEU DE: Báo cáo tháng
```

Requesting a chart in Plain Text:

```bash
java FactoryErrorContractDemo plain-text chart
```

```text
[UNSUPPORTED_PRODUCT] Định dạng PLAIN_TEXT không hỗ trợ sản phẩm CHART
```

The program exits with code **3** in this example. No `ChartRenderer` is created, and there is no automatic switch to HTML.

Entering an invalid format:

```bash
java FactoryErrorContractDemo htlm chart
```

```text
[INVALID_PARAMETER] Tham số 'format': không nhận 'htlm'; chỉ nhận html hoặc plain-text
```

The program exits with code **2**. No factory is created because the input was rejected at the format-parsing step.

Checking the product parameter:

```bash
java FactoryErrorContractDemo html map
```

```text
[INVALID_PARAMETER] Tham số 'product': chỉ nhận text hoặc chart; nhận 'map'
```

In other application code, calling `render(new ReportRequest("", true, List.of(10)))` triggers `InvalidParameterException` for `title`; calling with `List.of(-1, 30)` triggers an error for `percentages`. These cases are independent of whether HTML supports charts.

## 5. Deciding Validation Order and Where to Report Errors

A clear sequence is:

1. **Parse and validate factory selection:** is `format` in the list of valid formats?
2. **Validate the call's input data:** are `title`, numbers, sizes, and options valid?
3. **Check factory capabilities:** are the required products supported?
4. **Create products:** only after preliminary checks succeed.
5. **Execute work:** I/O or SDK errors are handled according to a separate operational policy.

In `ReportService`, all input and capability checks run before calling any renderer. This organization is valuable if document generation actually writes files or allocates resources.

You do not always have to use this exact order. For example, a system may prefer reporting “unsupported product” before validating detailed data for a product that will not be used. However, **the contract must be consistent**, and tests must reflect the chosen error precedence. In this example, parameter errors take precedence over product-support errors.

### Do Not Arbitrarily Replace Capability Checks with Exceptions

A client that knows in advance that charts are optional can write:

```java
if (factory.supports(ProductKind.CHART)) {
    ChartRenderer chart = factory.createChartRenderer();
    // Add chart if product requirements allow omitting it.
} else {
    // Clearly inform that this format has no charts,
    // or suggest that the user choose another format.
}
```

This is valid **only when omitting the chart is acceptable business behavior**. If the report strictly requires a chart, silently skipping it corrupts the document's meaning. In that case, call `factory.require(ProductKind.CHART)` and report the error to the user.

### Rules for `create` Methods

- A **succeeding** `createX()` method must return a non-null product from the right family.
- An **unsupported** `createX()` method must throw a dedicated error or not appear on that factory type's interface at all.
- A `createX()` method encountering a **genuine initialization failure** must report the actual root cause; do not turn every failure into `UnsupportedProductException`.

If products hold closeable resources, the contract must also state who owns and closes clients/streams, and must release already-created resources if a subsequent step fails.

## 6. Should `createChartRenderer` Be Placed on Every Factory?

The example places `createChartRenderer()` on the shared interface and throws an explicit error when a factory does not support it in order to demonstrate **optional capabilities**. However, that introduces a method `PlainTextFactory` cannot fulfill along a success path; it can surprise interface users and weaken the **Liskov Substitution Principle** if callers assume every method succeeds.

When designing a long-lived system, weigh these options:

| Option | Contract | When appropriate | Cost |
| --- | --- | --- | --- |
| **Shared interface + capability query** | `supports(CHART)` and `createChartRenderer()` with documented `UnsupportedProductException` | Many factories, capability sets vary by variant, clients can adapt by capability | Clients must know which parts are optional; test both `supports` and `create` |
| **Split interfaces by capability** | `TextDocumentFactory`; `ChartCapableFactory extends TextDocumentFactory` | Stable capability groupings, callers explicitly require chart-capable factories | Must select or check the right interface, avoiding blind casts |
| **Disallow factories missing products** | Every `DocumentFactory` must support every `create` method | A complete product family is a core application invariant | Providers missing a product must be excluded at configuration time or given a valid equivalent adapter |
| **Return `Optional<ChartRenderer>`** | Absence is represented in the return type | Missing charts are a common outcome and callers must handle the absent branch | `Optional.empty()` carries no detailed reason; parameter error rules are still needed |

Example of splitting capabilities:

```java
interface TextDocumentFactory {
    TextRenderer createTextRenderer();
}

interface ChartCapableFactory extends TextDocumentFactory {
    ChartRenderer createChartRenderer();
}
```

When a service **strictly requires charts**, its constructor can demand `ChartCapableFactory` instead of `TextDocumentFactory`. That rules out chartless factories right at dependency wiring. This is often the cleaner choice when capability groups change rarely and are known at compile time.

**Do not scatter `instanceof` across business logic** to probe concrete classes one by one. If selecting a capable factory is needed, perform it at the composition root or in a clearly responsible capability-selection mechanism.

## 7. Designing Error Details for Callers

Exceptions are useful when they give callers enough structured information to decide what to do next:

| Property | `InvalidParameterException` | `UnsupportedProductException` |
| --- | --- | --- |
| Purpose | Indicates an invalid request | Indicates the factory does not supply the product |
| Information to include | Parameter name, description of valid values | Format/factory family, product type |
| Example API error code | `INVALID_PARAMETER` | `UNSUPPORTED_PRODUCT` |
| Caller action | Fix parameter or configuration | Change format, drop optional requirement if allowed |
| Should caller retry identically? | No | No, unless system conditions genuinely change |

In the example, exceptions store `parameter()`, `format()`, and `product()` so callers can make decisions from structured data. Never force clients to parse error message strings to extract parameter names.

If the system exposes a REST API, the two cases can map to 4xx responses matching the API contract (for example, **400 Bad Request** for invalid parameters, **422 Unprocessable Content** for a syntactically valid format/product combination that cannot be processed). This is an API design choice, **not a mandatory HTTP mapping** of Abstract Factory. Response body details and status codes should remain consistent across the system.

Avoid putting passwords, access tokens, private document contents, or provider credentials into error messages or logs. For investigation, provide stable error codes, correlation IDs, and safe metadata.

## 8. Testing the Error Contract Across All Concrete Factories

A key strength of Abstract Factory is that multiple concrete factories share one interface. Consequently, you can run a shared **contract test** suite against every factory.

### Scenario Matrix to Test

| Input / factory | Expected outcome |
| --- | --- |
| `Format.parse("html")`, `Format.parse(" PLAIN-TEXT ")` | Parses successfully |
| `Format.parse(null)`, `Format.parse("")`, `Format.parse("htlm")` | `InvalidParameterException` with parameter `format` |
| `HtmlFactory.supports(TEXT/CHART)` | Both `true` |
| `PlainTextFactory.supports(TEXT)` | `true`; `createTextRenderer()` returns non-null |
| `PlainTextFactory.supports(CHART)` | `false`; `createChartRenderer()` throws `UnsupportedProductException` |
| `HtmlFactory.createChartRenderer()` with values in `[0, 100]` | Valid rendering |
| Chart values `-1`, `101`, or `null` | `InvalidParameterException` for `percentages` |
| Requesting chart in Plain Text with valid data | Throws `UnsupportedProductException` **before rendering** |
| Requesting chart with bad data on an unsupported factory | Per example rules, reports parameter error first |
| Any validly selected factory | Never returns a concrete product from another family |

The following JUnit Jupiter 5 snippet is a supplementary example placed in the same package as `FactoryErrorContractDemo`, using its nested types:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

import java.util.List;

class FactoryErrorContractDemoTest {

    @Test
    void rejectsInvalidFormat() {
        var error = assertThrows(
            FactoryErrorContractDemo.InvalidParameterException.class,
            () -> FactoryErrorContractDemo.Format.parse("htlm")
        );
        assertEquals("format", error.parameter());
    }

    @Test
    void plainTextDeclaresAndRejectsUnsupportedChart() {
        var factory = new FactoryErrorContractDemo.PlainTextFactory();

        assertTrue(factory.supports(
            FactoryErrorContractDemo.ProductKind.TEXT));
        assertFalse(factory.supports(
            FactoryErrorContractDemo.ProductKind.CHART));

        var error = assertThrows(
            FactoryErrorContractDemo.UnsupportedProductException.class,
            factory::createChartRenderer
        );
        assertEquals(
            FactoryErrorContractDemo.ProductKind.CHART,
            error.product()
        );
        assertEquals(
            FactoryErrorContractDemo.Format.PLAIN_TEXT,
            error.format()
        );
    }

    @Test
    void validatesDataBeforeCheckingCapability() {
        var service = new FactoryErrorContractDemo.ReportService(
            new FactoryErrorContractDemo.PlainTextFactory()
        );
        assertThrows(
            FactoryErrorContractDemo.InvalidParameterException.class,
            () -> service.render(
                new FactoryErrorContractDemo.ReportRequest(
                    "Báo cáo", true, List.of(-1, 50)
                )
            )
        );
    }
}
```

This illustrative test verifies **error types and structured data**, without depending on exact message wording. Additional tests should verify that a factory declaring `supports(X) == true` never throws `UnsupportedProductException` when creating a valid product X. With many factories, `@ParameterizedTest` combined with `@MethodSource` can reuse the test suite.

When adding a new factory, test both its **support matrix** and **actual product creation**, rather than checking only a single happy path. Consistent error contracts must be verified across all concrete factories.

## 9. Common Design Mistakes

**Silently falling back to a default after receiving a bad parameter.** If someone inputs `htlm` and the system quietly switches to HTML, a configuration bug can linger unnoticed. Use defaults only when a parameter **is allowed to be omitted**, not for a value that was supplied incorrectly.

**Returning `null` when unsupported.** Clients struggle to distinguish “unsupported” from an initialization error. Declare an explicit representation: a dedicated exception, `Optional`, or a status-bearing result type.

**Throwing the same exception for every failure.** Do not throw `UnsupportedProductException` when chart data has negative values or when an SDK file write times out. Different recovery actions require different error types.

**Checking capabilities after producing side effects.** If half a document is written before discovering a missing chart renderer, the application may leave behind an incomplete file. Check all required capabilities before writing, or design rollback/cleanup mechanisms.

**Letting the capability table drift out of sync with the implementation.** `supports(CHART)` returning `true` while `createChartRenderer()` throws “unsupported” is a contract bug. Write contract tests that catch this contradiction.

**Stuffing every optional capability into an oversized interface.** A factory with dozens of methods where most concrete factories support only a few is hard to use properly. Once differences stabilize, consider splitting interfaces around groups of genuinely related products.

## 10. Practice Exercise

An invoice-exporting application has the following product families:

- `PdfInvoiceFactory`: supports `TextRenderer`, `TableRenderer`, and `DigitalSignatureRenderer`.
- `CsvInvoiceFactory`: supports `TextRenderer` and `TableRenderer`; **does not support embedded digital signatures**.

The system receives `InvoiceRequest(format, rows, includeSignature)`.

Answer and try implementing in code:

1. Which values of `format` are considered valid? What error should `format="pdff"` raise?
2. When `rows` contains negative monetary amounts violating business rules, which error should be thrown? Should it be validated at the client or at the concrete factory?
3. When `format="csv"` and `includeSignature=true`, which exception should the contract throw, and with what metadata?
4. How do you check all required capabilities **before** opening the invoice output file?
5. When `includeSignature=false`, why shouldn't you call `createDigitalSignatureRenderer()` just to test whether it can be created?
6. If one factory supplies only text and tables, would you keep `supports` on the shared interface or split out `SignableInvoiceFactory`? Explain based on client needs.
7. Write a contract test ensuring `supports(SIGNATURE) == false` always results in a consistent unsupported error and never returns `null`.

Hint: clearly distinguish **bad data**, **a valid feature request that the factory lacks**, and **operational failures**. Only then decide between exceptions, result types, or splitting interfaces.

---

**Takeaway:** in Abstract Factory, **the product creation contract includes how failures are reported**. Separating invalid parameters from unsupported products, publishing optional capabilities, and validating early give every concrete factory consistent behavior. When a product type is mandatory across all families, the interface should guarantee its creation; when a product exists in only some families, the design must represent that optionality explicitly.
