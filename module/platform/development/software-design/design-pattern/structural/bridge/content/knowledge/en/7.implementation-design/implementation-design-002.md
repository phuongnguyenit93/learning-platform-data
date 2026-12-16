# Encapsulating Library, Protocol, and Data Format Details Inside the Implementation

In the **Bridge** pattern, the abstraction works against a stable implementation contract. `ConcreteImplementor` classes implement that contract using specific technologies. This is the right boundary for encapsulating third-party libraries, communication protocols, and data formats.

For example, a report might be exported to PDF using a document generation library, or sent to a remote service over HTTP as JSON. The business side only needs to ask to "export the report." It does not need to know the name of the PDF library, how to build an HTTP request, the `Content-Type` header, the JSON structure on the wire, or how to close the library's resources.

The goal is not to hide all technical details from the entire system. The goal is to place each detail on the right side of the Bridge: the abstraction retains the business meaning; the implementation takes responsibility for turning that meaning into concrete operations on libraries, protocols, and formats.

## 1. The Boundary Between Abstraction and Implementation

Consider a report exporting system. There are two dimensions of variation:

- **Abstraction:** report types, such as financial reports and operations reports. Each type decides the content, aggregation rules, and business meaning.
- **Implementation:** ways to export or distribute the report, such as generating a PDF on the server, sending JSON to an API, or writing HTML to a file.

The abstraction holds a reference to the common implementation interface. Each concrete implementor converts the neutral report model into its own representation and delivery mechanism.

```mermaid
flowchart TB
    C[Client]
    subgraph A[Abstraction dimension]
        R[Report]
        F[FinancialReport]
        O[OperationsReport]
        R --> F
        R --> O
    end
    subgraph I[Implementation dimension]
        S[ReportSink]
        P[PdfReportSink]
        H[HttpJsonReportSink]
        S --> P
        S --> H
    end
    C --> R
    R -. holds reference .-> S
    P --> PL[PDF Library]
    H --> HT[HTTP client]
    H --> J[JSON codec]
```

In this design, `ReportSink` is the implementation contract. `PdfReportSink` and `HttpJsonReportSink` are two concrete implementors. They may use different libraries and protocols, yet the abstraction only sees the `publish` contract.

## 2. Three Categories of Details That Belong Inside the Implementation

### Libraries and SDKs

Libraries for generating PDFs, processing spreadsheets, encrypting data, connecting to databases, or calling vendor APIs usually have their own APIs. Those APIs may carry proprietary data types, exceptions, resource management rules, and naming conventions.

The concrete implementor should be the place that calls that library. If the library is replaced, the change is largely confined to the corresponding implementation. The abstraction should not have to import types like `PdfDocument`, `Workbook`, `ObjectMapper`, or a vendor-specific request class.

### Protocols

A protocol specifies how components exchange data with each other. For example:

- HTTP specifies requests, responses, methods, headers, status codes, and connection handling.
- SMTP specifies how email is sent through a mail server.
- JDBC specifies how an application interacts with a database through a driver.
- A message broker may use its own protocol and conventions for sending, receiving, or acknowledging messages.

Details such as endpoints, headers, handshakes, timeouts, retries, authentication, and status codes generally belong in the implementation. The abstraction should only accept or emit neutral business concepts, unless a technical detail is genuinely a business requirement that must be represented at a high level.

### Data Formats

A format describes how data is represented. For example, JSON, XML, CSV, HTML, and PDF have different structures and rules. The concrete implementor converts neutral data into the format required by the destination.

Do not let the abstraction return JSON strings, build XML elements, concatenate CSV with commas, or hold PDF bytes. Those data types bind the abstraction to a specific format. Instead, the abstraction can produce a model such as `ReportDocument` containing a title and content sections. Each implementation converts this model into the target format itself.

| Detail | Appropriate location | Example |
|---|---|---|
| Rules for selecting report metrics | Abstraction / business domain | Financial report calculates total revenue for the period. |
| PDF library API | Concrete implementor | Create pages, set fonts, write content, and save the file. |
| HTTP method, headers, endpoint | Concrete implementor | Send `POST`, set `Content-Type`, and handle the response. |
| JSON, XML, CSV, PDF | Concrete implementor | Convert the neutral model into formatted bytes or content. |
| Report name, reporting period, content items | Shared neutral model | `ReportDocument`, `ReportSection`. |

## 3. Designing a Neutral Implementation Contract

The implementation contract should express the **capability that the abstraction needs**, rather than mirroring the API of an underlying library or protocol. For the report example, the abstraction needs to request publishing a report document:

```java
import java.util.List;

record ReportSection(String heading, String content) {}

record ReportDocument(String title, List<ReportSection> sections) {
    ReportDocument {
        sections = List.copyOf(sections);
    }
}

interface ReportSink {
    void publish(ReportDocument document);
}
```

`ReportDocument` is the application's neutral model. It does not contain `HttpRequest`, `JsonNode`, `PdfPage`, `Workbook`, or encoded bytes. `ReportSink` only describes the outcome the abstraction needs to achieve: delivering the document to an export destination.

The abstraction builds the business content and delegates exporting:

```java
import java.util.List;
import java.util.Objects;

abstract class Report {
    private final ReportSink sink;

    protected Report(ReportSink sink) {
        this.sink = Objects.requireNonNull(sink);
    }

    public final void export() {
        sink.publish(createDocument());
    }

    protected abstract ReportDocument createDocument();
}

class FinancialReport extends Report {
    FinancialReport(ReportSink sink) {
        super(sink);
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument(
            "Financial Report",
            List.of(
                new ReportSection("Revenue", "Revenue this period: 120000"),
                new ReportSection("Expenses", "Expenses this period: 75000")
            )
        );
    }
}

class OperationsReport extends Report {
    OperationsReport(ReportSink sink) {
        super(sink);
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument(
            "Operations Report",
            List.of(
                new ReportSection("Orders", "Processed: 980"),
                new ReportSection("Incidents", "Tracking: 4")
            )
        );
    }
}
```

The report classes know what content needs to be exported. They do not know whether the document will become PDF, JSON, or HTML. When adding a new format, `FinancialReport` or `OperationsReport` does not need to be modified if the `ReportSink` contract still satisfies the requirements.

## 4. Concrete Implementors Encapsulating Libraries and Formats

### Exporting PDF with a document library

`PdfReportSink` takes the neutral model and calls the PDF library. Types like `PdfDocument` and `PdfLibrary` in the example represent the proprietary API of the chosen library; they appear only in the implementation package.

```java
// PdfLibrary and PdfDocument belong to the chosen PDF library.
final class PdfReportSink implements ReportSink {
    private final PdfLibrary pdfLibrary;

    PdfReportSink(PdfLibrary pdfLibrary) {
        this.pdfLibrary = pdfLibrary;
    }

    @Override
    public void publish(ReportDocument report) {
        try (PdfDocument pdf = pdfLibrary.createDocument()) {
            pdf.setTitle(report.title());

            for (ReportSection section : report.sections()) {
                pdf.addHeading(section.heading());
                pdf.addParagraph(section.content());
            }

            pdf.save();
        } catch (PdfLibraryException exception) {
            throw new ReportPublicationException(
                "Could not generate PDF file for the report.", exception
            );
        }
    }
}
```

The concrete implementor is responsible for creating the document, setting the title, adding content sections, saving, and closing resources. If the PDF library changes, you can modify `PdfReportSink` or an internal facade wrapping the library. `Report` and the report subclasses do not need to know the new API.

### Sending JSON over HTTP

Another concrete implementor can send the report to a remote service. This implementation is responsible for mapping the internal model to the API payload, encoding JSON, creating the HTTP request, and checking the response.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import com.fasterxml.jackson.databind.ObjectMapper;

// ObjectMapper is the JSON library API; HttpClient is the HTTP client.
final class HttpJsonReportSink implements ReportSink {
    private final HttpClient httpClient;
    private final ObjectMapper jsonMapper;
    private final URI endpoint;

    HttpJsonReportSink(
        HttpClient httpClient,
        ObjectMapper jsonMapper,
        URI endpoint
    ) {
        this.httpClient = httpClient;
        this.jsonMapper = jsonMapper;
        this.endpoint = endpoint;
    }

    @Override
    public void publish(ReportDocument report) {
        try {
            ApiReportPayload payload = ApiReportPayload.from(report);
            byte[] body = jsonMapper.writeValueAsBytes(payload);

            HttpRequest request = HttpRequest.newBuilder(endpoint)
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofByteArray(body))
                .build();

            HttpResponse<Void> response = httpClient.send(
                request, HttpResponse.BodyHandlers.discarding()
            );

            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new ReportPublicationException(
                    "Remote report service rejected the request: HTTP "
                        + response.statusCode()
                );
            }
        } catch (IOException exception) {
            throw new ReportPublicationException(
                "Could not send report over HTTP.", exception
            );
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new ReportPublicationException(
                "Report send request was interrupted.", exception
            );
        }
    }
}
```

`ApiReportPayload` is the JSON structure matching the destination service's contract. It can differ from `ReportDocument`; the `from` method performs the mapping between the internal model and the external payload. For example, the destination service might require `name` and `entries` fields instead of `title` and `sections`:

```java
import java.util.List;

record ApiSection(String label, String value) {}

record ApiReportPayload(String name, List<ApiSection> entries) {
    static ApiReportPayload from(ReportDocument report) {
        List<ApiSection> entries = report.sections().stream()
            .map(section -> new ApiSection(
                section.heading(), section.content()
            ))
            .toList();

        return new ApiReportPayload(report.title(), entries);
    }
}
```

Thanks to this mapping, changes to field names, JSON structure, or API version primarily affect this implementation.

The code snippet is a structural example: `ReportPublicationException` and the PDF library classes must be defined or provided in the actual implementation package. They do not belong to the abstraction's API.

## 5. Wiring Both Dimensions at the Composition Root

The client creates the abstraction together with the appropriate concrete implementor. The choice can be based on configuration, runtime environment, or task requirements. Concrete class selection should live in the composition root, a factory, or a dependency injection container.

```java
ReportSink pdfSink = new PdfReportSink(pdfLibrary);
ReportSink remoteSink = new HttpJsonReportSink(
    httpClient, objectMapper, reportEndpoint
);

Report financialPdf = new FinancialReport(pdfSink);
Report operationsRemote = new OperationsReport(remoteSink);

financialPdf.export();
operationsRemote.export();
```

The two dimensions are combined independently. `FinancialReport` can use `HttpJsonReportSink`; `OperationsReport` can use `PdfReportSink`. If `HtmlFileReportSink` needs to be added, you only need to implement `ReportSink` and wire it up at the composition root.

Do not place library or protocol selection inside the report classes:

```java
// Avoid concrete dependencies like this inside the abstraction:
if (format.equals("pdf")) {
    new PdfLibrary().create(...);
} else if (format.equals("json")) {
    new ObjectMapper().writeValueAsString(...);
}
```

Such branching makes the abstraction aware of concrete technologies. When adding a format, changing an endpoint, or swapping a library, the business classes would have to change as well.

## 6. Encapsulating Exceptions, Configuration, and Resource Lifecycles

Hiding libraries and protocols is not merely moving API calls into another class. The concrete implementor must own the technical rules associated with that technology.

### Translating technical exceptions into contract-level errors

A PDF library can throw `PdfLibraryException`; an HTTP client can throw `IOException` or return an error status code. Do not force `FinancialReport` to catch exceptions specific to each library.

You can define an error at the application or implementation contract level:

```java
class ReportPublicationException extends RuntimeException {
    ReportPublicationException(String message) {
        super(message);
    }

    ReportPublicationException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

The concrete implementor translates technical errors into an error meaningful to the report export operation and preserves the original cause (`cause`) for logging or diagnostics. If the client needs to react differently to business errors like "not authorized to export" and infrastructure errors like "service temporarily unreachable," represent the error categories at an appropriate contract level instead of leaking the library's entire exception hierarchy.

### Keeping technical configuration inside the implementation

Endpoints, API keys, certificates, timeouts, retry policies, file paths, PDF fonts, and compression options are usually implementation configuration. Pass them through the constructor or configuration of the implementation module. Do not make `Report` accept `HttpClient`, `ObjectMapper`, `PdfPageSize`, or similar types.

A business rule such as "quarterly reports must be retained for at least seven years" may belong to the business domain. Conversely, "HTTP requests time out after five seconds" is usually an operational detail. Classify by meaning and who is responsible for the change, not merely by whether the value lives in a configuration file.

### Managing resources by proper owner

The concrete implementor should know which resources it creates and which are shared from outside. A PDF file or stream created for a single export typically needs to be closed within the export operation itself. A shared `HttpClient` injected from the application should usually not be closed after each report. The lifecycles of connection pools, sessions, writers, and streams must be clearly specified to avoid leaks or accidentally closing shared resources.

## 7. Contract Abstraction Level: Stable Enough, Not Too Generic

A good contract describes the required capability without repeating the library's API. However, if the contract is too generic, the abstraction can lose semantics and the implementation must guess intent from obscure parameters.

For example, the following contract is usually too low-level and tied to formatting:

```java
interface ReportSink {
    void writeBytes(byte[] bytes, String mimeType, String fileName);
}
```

If `Report` has to produce `bytes` itself and choose the MIME type and file name, it already has to know how the data is represented. `PdfReportSink` and `HttpJsonReportSink` are no longer responsible for converting the business model into the target format.

The following contract has clearer semantics for this example:

```java
interface ReportSink {
    void publish(ReportDocument document);
}
```

Conversely, do not create a massive interface with dozens of methods tailored to individual libraries. Include in the contract only the capabilities the abstraction actually needs. Features specific to one implementation can be configured or extended within that module, provided they do not leak technical details into the abstraction.

Consider splitting the interface when there are multiple export destinations with responsibilities so different that a single contract becomes hard to understand. Bridge does not require forcing every technology into one universal interface; the contract must reflect the real shared role of the concrete implementors.

## 8. Package Organization and Dependency Direction

One possible organization is:

```text
report/
  abstraction/
    Report.java
    FinancialReport.java
    OperationsReport.java
  contract/
    ReportSink.java
    ReportDocument.java
    ReportSection.java
  implementation/
    pdf/
      PdfReportSink.java
      PdfLibrary.java
    http/
      HttpJsonReportSink.java
      ApiReportPayload.java
    html/
      HtmlFileReportSink.java
  bootstrap/
    ReportConfiguration.java
```

The abstraction side depends on the neutral contract and neutral data model. The implementations depend on the contract and may also depend on their own libraries. The composition root knows the concrete classes in order to wire the application together.

```mermaid
flowchart LR
    A[Abstraction] --> C[Neutral contract]
    P[PDF implementation] --> C
    H[HTTP JSON implementation] --> C
    P --> L[PDF Library]
    H --> J[HTTP client and JSON codec]
    B[Composition root] --> A
    B --> P
    B --> H
```

Do not let the abstraction package import the implementation package just to instantiate a concrete class. If the dependency direction is inverted like that, swapping a library or adding a concrete implementor can force changes in high-level classes.

## 9. Testing the Implementation Boundary

Separating the contract enables testing each side according to its responsibility.

**Testing the abstraction with a fake implementor:** create a `FakeReportSink` that records the `ReportDocument` sent to it. Then verify that `FinancialReport` produces the right title, content sections, and calls `publish` exactly once. This test does not need to initialize a PDF library or HTTP client.

**Testing the concrete implementor:**

- For `PdfReportSink`, use the PDF library in a test environment or a fake facade to verify the title, content sections, and document save operation.
- For `HttpJsonReportSink`, use a fake HTTP server or fake transport to verify the endpoint, method, headers, JSON payload, and status code handling.
- Test timeout errors, encoding errors, unsuccessful responses, and resource closing.

**Shared contract tests:** if multiple concrete implementors implement `ReportSink`, you can use a contract test suite to verify that they all accept valid report models and report errors according to the published convention.

These tests help detect accidentally letting library data types or exceptions leak into the abstraction. For instance, if changing the JSON mapper causes `FinancialReport` to fail compilation, the dependency boundary is broken.

## 10. Common Design Mistakes

- **Bringing library types into the abstraction:** `Report.export(PdfDocument document)` makes the business API depend on the PDF library.
- **Letting the abstraction serialize data itself:** Building JSON or CSV inside `FinancialReport` couples business rules to a format.
- **Bringing HTTP into the high-level contract:** Parameters such as `HttpRequest`, headers, and status codes make `Report` aware of the transport protocol.
- **Renaming a class without creating a real boundary:** A `PdfReportSink` class that still leaks `PdfDocument` through the interface means the abstraction has not been properly separated.
- **Too low-level a contract:** `writeBytes` forces the abstraction to handle data representation itself.
- **Too broad a contract:** An interface with `renderPdf`, `writeCsv`, `postJson`, and `sendEmail` methods mixes multiple responsibilities, and no concrete implementor can naturally implement all of them.
- **Swallowing technical errors:** Catching exceptions and ignoring them misleads the client into thinking the report was exported successfully.
- **Misassigning resource ownership:** Closing a shared HTTP client or forgetting to close documents and streams created by an export operation.

## 11. Design and Review Process

When introducing a new library, protocol, or format into a Bridge system, go through these steps:

1. Identify what business outcome the abstraction needs to achieve and what neutral data model describes that outcome.
2. Define the implementor contract using meaningful operations, avoiding parameters and data types tied to a library.
3. Create the concrete implementor for the specific technology; place SDK calls, protocol handling, serialization, timeouts, retries, and resource management there.
4. Convert between the neutral model and external payloads or formats inside the implementation.
5. Translate technical exceptions into contract-level errors and preserve the original cause for diagnostics.
6. Wire the concrete implementor with the abstraction at the composition root or dependency injection container.
7. Test the abstraction independently of libraries, and test the implementation with realistic protocol, format, and error scenarios.
8. Try swapping a library or adding a format. If business classes must change as well, inspect what data types and dependencies have leaked across the boundary.

## 12. Self-Check

**Scenario A:** `FinancialReport` calls `ObjectMapper.writeValueAsString()` and passes the JSON string to `ReportSink`. Has the design encapsulated the format inside the implementation?

**Suggested answer:** Not yet. The abstraction still knows about JSON and is responsible for serialization. Have it produce a `ReportDocument`; the concrete implementor maps it to the payload and encodes JSON.

**Scenario B:** An `HttpJsonReportSink` uses an HTTP client and a JSON mapper. Do `HttpClient` and `ObjectMapper` need to be included in the `ReportSink` interface?

**Suggested answer:** No. Those are internal dependencies of the concrete implementor. The shared contract only needs `publish(ReportDocument)` if that is the capability the abstraction requires.

**Scenario C:** The destination service switches from JSON to XML while still accepting the same report content. Which part should change?

**Suggested answer:** The concrete implementor responsible for communicating with that service needs to swap its serializer or payload mapping. `Report` and the neutral business model should not change if the report's semantics have not changed.

**Scenario D:** Financial reports have a mandatory seven-year retention rule. Is this an implementation detail because it relates to where files are stored?

**Suggested answer:** Not necessarily. Retention duration may be a business or regulatory rule and need to be represented at the business level. How a specific provider's retention metadata, storage class, or lifecycle rule is configured is the implementation detail.

When designing a Bridge, keep the implementation contract neutral enough for the abstraction to describe what it wants to achieve. The concrete implementor takes responsibility for turning that request into library calls, protocol exchanges, and specifically formatted data. This boundary lets you change technologies without propagating changes into business classes.
