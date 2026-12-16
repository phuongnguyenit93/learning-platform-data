# Separating High-Level Business APIs from Implementation APIs Without Forcing Them to Match

In the **Bridge** design pattern, the abstraction and the implementor have two contracts serving two distinct responsibilities. The abstraction's API describes what the client wants to request at a business or functional level. The implementor's API describes the operations the abstraction needs in order to delegate work to the implementation side. The two APIs must work together, yet **they do not need to share the same method names, method counts, parameters, or level of granularity**.

For example, the business side might expose only an **export()** operation to export a complete report. The implementation side might require steps such as **begin()**, **writeParagraph()**, **finish()**, and **abort()** to construct a document. The abstraction orchestrates those steps, while the implementor decides how to render them into HTML, Markdown, or another format.

## 1. Two contracts answer two different questions

When designing a Bridge, clearly distinguish two questions:

- **Abstraction API:** What work does the client want to ask the system to do? This contract should express the goal at a level the client understands and needs to use.
- **Implementor API:** What capabilities does the abstraction need from the implementation to accomplish that goal? This contract defines the operations the abstraction will delegate.

In the report export example, the client only needs to know **Report.export()**. The client does not need to know how the report opens a document, writes individual paragraphs, or closes it. Those steps belong to the **DocumentOutput** contract.

| Aspect | Abstraction API | Implementor API |
|---|---|---|
| Direct consumer | Client or business layer | Abstraction and refined abstraction classes |
| Purpose | Express high-level functionality | Provide implementation capabilities needed by the abstraction |
| Level of detail | In business terms | In terms of implementation operations or protocol |
| Example | **Report.export()** | **begin(title)**, **writeParagraph(text)**, **finish()**, **abort()** |
| Reason to change | Business rules or features | How data is formatted, stored, or transmitted |

Bridge does not require the two APIs to mirror each other. A single high-level method can coordinate multiple implementor operations; conversely, a single implementor operation can be used by multiple high-level methods. What matters is that the abstraction depends only on the defined implementor contract, not on the proprietary API of any specific technology.

## 2. Example: exporting reports through a high-level API

Suppose the system has monthly reports and audit reports. Clients need to request exporting each kind of report without caring about the output format. We can organize two dimensions:

- Abstraction dimension: **Report**, **MonthlyReport**, and **AuditReport**.
- Implementor dimension: **DocumentOutput**, **HtmlDocumentOutput**, and **MarkdownDocumentOutput**.

**Report** exposes the high-level **export()** operation. When executed, it retrieves the title, supplies the body content according to the report type, and uses the **DocumentOutput** contract to write the document. The HTML and Markdown exporters implement the document-writing protocol in their own ways.

~~~mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -DocumentOutput output
        +export() String
        #title() String
        #writeBody(output)
    }
    class MonthlyReport
    class AuditReport
    class DocumentOutput {
        <<Implementor>>
        +begin(title)
        +writeParagraph(text)
        +finish() String
        +abort()
    }
    class HtmlDocumentOutput
    class MarkdownDocumentOutput

    Report <|-- MonthlyReport
    Report <|-- AuditReport
    DocumentOutput <|.. HtmlDocumentOutput
    DocumentOutput <|.. MarkdownDocumentOutput
    Report --> DocumentOutput : delegates
~~~

The diagram illustrates the two inheritance or contract-implementation relationships within each dimension. The link from **Report** to **DocumentOutput** is composition/association: the abstraction holds an implementor reference and delegates work across that interface.

## 3. The implementor API does not need to mimic the abstraction API

Compare the two contracts in the example:

~~~java
// High-level business API used by the client.
abstract class Report {
    public abstract String export();
}

// Implementation API needed by the abstraction to produce a document.
interface DocumentOutput {
    void begin(String title);
    void writeParagraph(String text);
    String finish();
    void abort();
}
~~~

**Report.export()** expresses a complete request. **DocumentOutput**, on the other hand, describes a multi-step ordered protocol. There is no reason to make these methods match in name or signature:

| Client request | Abstraction action | Abstraction delegates |
|---|---|---|
| Export report | **export()** | **begin(title)** |
| Add report content to document | Concrete report's **writeBody(output)** | One or more **writeParagraph(text)** calls |
| Finalize document | Finish export workflow | **finish()** |
| Handle error during document generation | Cancel current workflow and propagate error | **abort()** |

One high-level method can invoke multiple implementor operations in sequence. The implementation side does not need to know whether the client called **export()** or what type of report it is. It only needs to fulfill the document-writing contract correctly.

Avoid forcing an **export()** method onto every implementor just to make the two APIs look identical. Doing so hides the steps the abstraction needs to orchestrate and blurs responsibility boundaries. Conversely, do not push all implementation details into the abstraction's public API merely because one backend needs them.

## 4. Define the implementor contract around real needs

The implementor contract should contain the exact capabilities the abstraction needs, with stable meanings clear enough for any concrete implementor to fulfill. Before adding a method, determine:

1. Which step does the abstraction need to complete?
2. In what ways can concrete implementors perform that step?
3. Does the method express a general capability, or does it expose details of a specific library?
4. Are call ordering, state transitions, and error handling clear?

In the example, **DocumentOutput** provides four operations:

- **begin(title)** starts a new document and writes the title.
- **writeParagraph(text)** appends a paragraph to the currently open document.
- **finish()** completes the document and returns the generated content.
- **abort()** cancels the in-progress document if the workflow encounters an error.

The contract must also document usage rules. For this example:

- **begin()** opens a new writing session; it must not be called while a previous session is still open.
- **writeParagraph()** is valid only after **begin()** and before **finish()** or **abort()**.
- **finish()** closes the current session and returns the result; afterward, a new session may be started.
- **abort()** cancels the open session and can be safely called when no session is active.

This is a stateful protocol. Without documenting the lifecycle, concrete implementors might interpret calling **writeParagraph()** before **begin()**, calling **finish()** twice, or reusing the object after completion differently.

The contract should not include types or methods meaningful only to one backend, such as **appendHtmlTag()**, **writeMarkdownHeading()**, or a PDF library's proprietary configuration object. If the abstraction needs a shared concept like a title or paragraph, represent it with neutral data. Each concrete implementor translates that data into the syntax or commands of its respective technology.

## 5. Java example: two distinct APIs collaborating across Bridge

The following snippet can be placed in **ImplementorContractDemo.java**. **Report.export()** is the high-level API. **DocumentOutput** is the implementation API with finer-grained operations. Two report classes extend the abstraction; two document exporters implement the implementor.

~~~java
import java.util.Objects;

// Implementor: format-neutral document writing contract.
interface DocumentOutput {
    void begin(String title);
    void writeParagraph(String text);
    String finish();
    void abort();
}

// Concrete Implementor: builds an HTML document.
final class HtmlDocumentOutput implements DocumentOutput {
    private StringBuilder buffer = new StringBuilder();
    private boolean open;

    @Override
    public void begin(String title) {
        ensureClosed();
        buffer = new StringBuilder();
        buffer.append("<article><h1>")
                .append(escape(title))
                .append("</h1>");
        open = true;
    }

    @Override
    public void writeParagraph(String text) {
        ensureOpen();
        buffer.append("<p>")
                .append(escape(text))
                .append("</p>");
    }

    @Override
    public String finish() {
        ensureOpen();
        buffer.append("</article>");
        open = false;
        return buffer.toString();
    }

    @Override
    public void abort() {
        buffer.setLength(0);
        open = false;
    }

    private void ensureOpen() {
        if (!open) {
            throw new IllegalStateException("No document is open");
        }
    }

    private void ensureClosed() {
        if (open) {
            throw new IllegalStateException("A document is already open");
        }
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
    }
}

// Concrete Implementor: builds a Markdown document.
final class MarkdownDocumentOutput implements DocumentOutput {
    private StringBuilder buffer = new StringBuilder();
    private boolean open;

    @Override
    public void begin(String title) {
        ensureClosed();
        buffer = new StringBuilder("# ")
                .append(title)
                .append("\n\n");
        open = true;
    }

    @Override
    public void writeParagraph(String text) {
        ensureOpen();
        buffer.append(text).append("\n\n");
    }

    @Override
    public String finish() {
        ensureOpen();
        open = false;
        return buffer.toString();
    }

    @Override
    public void abort() {
        buffer.setLength(0);
        open = false;
    }

    private void ensureOpen() {
        if (!open) {
            throw new IllegalStateException("No document is open");
        }
    }

    private void ensureClosed() {
        if (open) {
            throw new IllegalStateException("A document is already open");
        }
    }
}

// Abstraction: high-level API for the client.
abstract class Report {
    private final DocumentOutput output;

    protected Report(DocumentOutput output) {
        this.output = Objects.requireNonNull(output, "output");
    }

    public final String export() {
        try {
            output.begin(title());
            writeBody(output);
            return output.finish();
        } catch (RuntimeException ex) {
            output.abort();
            throw ex;
        }
    }

    protected abstract String title();

    protected abstract void writeBody(DocumentOutput output);
}

// Refined Abstractions: distinct business content and rules.
final class MonthlyReport extends Report {
    MonthlyReport(DocumentOutput output) {
        super(output);
    }

    @Override
    protected String title() {
        return "Monthly Report";
    }

    @Override
    protected void writeBody(DocumentOutput output) {
        output.writeParagraph("Revenue this month grew by 8%.");
        output.writeParagraph("Returning customer rate reached 42%.");
    }
}

final class AuditReport extends Report {
    AuditReport(DocumentOutput output) {
        super(output);
    }

    @Override
    protected String title() {
        return "Audit Report";
    }

    @Override
    protected void writeBody(DocumentOutput output) {
        output.writeParagraph("There are 3 transactions that need review.");
        output.writeParagraph("All changes must have an audit trail.");
    }
}

public class ImplementorContractDemo {
    public static void main(String[] args) {
        Report monthlyHtml =
                new MonthlyReport(new HtmlDocumentOutput());
        Report auditMarkdown =
                new AuditReport(new MarkdownDocumentOutput());

        System.out.println(monthlyHtml.export());
        System.out.println(auditMarkdown.export());
    }
}
~~~

### Tracing the call flow from business API to implementation API

When the client calls **monthlyHtml.export()**, processing proceeds as follows:

1. **Report.export()** retrieves the title from **MonthlyReport**.
2. The abstraction calls **DocumentOutput.begin(title)** to start the document.
3. **MonthlyReport.writeBody()** provides business content via **writeParagraph()** calls.
4. The concrete implementor turns each paragraph into HTML or Markdown.
5. **Report.export()** calls **finish()** and returns the result to the client.

The client calls only a single method, **export()**. It does not manually invoke **begin()**, loop over paragraphs, call **finish()**, or deal with formatting syntax. That workflow belongs to the abstraction and the implementor.

Both output classes share the same contract yet produce different representations. **HtmlDocumentOutput** adds HTML tags and escapes special characters in content. **MarkdownDocumentOutput** adds a Markdown heading and separates paragraphs. The report classes need no conditional branches to choose formatting syntax.

## 6. What needs to remain stable in an implementor contract?

A Java interface only guarantees that classes share method signatures. It is not enough to guarantee that classes implement the same meaning. An implementor contract must also align on semantics:

- **Preconditions:** When is an operation allowed to be called? For instance, **writeParagraph()** requires an open document.
- **Postconditions:** After a successful call, what must the state or return value be? For instance, **finish()** returns the complete document and closes the writing session.
- **Operation ordering:** Must one operation strictly precede another?
- **Errors:** Are failures reported via exceptions, error results, or another mechanism? Implementors must follow the same abstraction expectations.
- **Resources:** Who is responsible for closing files, connections, or streams? **finish()** and **abort()** must have consistent meanings.
- **Reusability:** After completion or cancellation, can the object start a new session, or must a new instance be created?

If one concrete implementor silently ignores **abort()**, while another clears partial data, the abstraction will exhibit inconsistent behavior when errors occur. Document the semantics explicitly and test all implementors against the same set of scenarios.

The contract should also stay appropriately small. Do not add dozens of operations merely because one backend offers them. The abstraction should see only the capabilities it truly needs to fulfill its function. Backend-specific capabilities can remain inside concrete implementors or be modeled by another abstraction if they represent an independent dimension of variation.

## 7. When should a DTO or neutral data model be used?

If the abstraction needs to pass complex content across the implementor, numerous loose parameters can make the interface hard to evolve. In that case, create a technology-neutral data model such as **Document**, **DocumentSection**, or **ReportData**.

For example, instead of passing a long list of parameters—title, author, timestamp, table list, and footer—into multiple methods, the abstraction can construct a **ReportDocument** object. The implementor receives this object and translates it into the target format.

A neutral model should describe the meaning of the data, without containing **HtmlElement**, **MarkdownNode**, or types specific to a PDF library. Introducing technology-specific types into the shared model makes the abstraction depend on a concrete implementor again.

A DTO is not always necessary. For a small contract like **begin**, **writeParagraph**, and **finish**, simple parameters are clear enough. Create a data model only when it helps represent a multi-part business or document structure that can be consumed across multiple implementors.

## 8. Signs of a poorly designed contract

- **Two APIs mechanically forced to look identical.** Every abstraction method has a matching implementor method even when their semantics differ. Design the implementor around the capabilities the abstraction actually needs.
- **Abstraction directly calls a specific library's API.** For example, **Report** uses **HtmlBuilder.startTag()** or a PDF library's configuration type. That breaks implementor independence.
- **Implementor knows concrete business types.** If **HtmlDocumentOutput** checks **instanceof MonthlyReport** to decide how to build a document, business responsibility has leaked into the implementation dimension.
- **Overly broad contract.** The interface contains many operations the abstraction never uses, forcing every implementor to supply unrelated capabilities.
- **Overly narrow contract or missing semantics.** No proper way to finalize, cancel, or report errors; implementors fall back on conflicting implicit conventions.
- **Client knows the implementation protocol.** The client has to call **begin()**, **writeParagraph()**, and **finish()** itself instead of calling **Report.export()**. Implementation details have leaked out past the abstraction.

## 9. Refactoring when the business API depends on a technology API

Suppose **MonthlyReport** calls an HTML library directly. To decouple the contract:

1. Identify the operations the report actually needs, such as starting a document, adding content, and finalizing.
2. Define the implementor contract in neutral terms without using class names or types specific to the current library.
3. Create a concrete implementor wrapping the current library and mapping neutral operations onto its API.
4. Inject the implementor reference into the abstraction via constructor. Replace technology-specific calls with calls through the interface.
5. Keep the high-level API stable for the client; let the abstraction coordinate the sequence of implementor operations.
6. Add a second concrete implementor, such as Markdown, to verify the contract was not designed solely around the original library.
7. Test success paths, mid-workflow failures, document cancellation, and implementor reuse.

If an existing library has an API very different from the neutral contract, an adapter class can translate calls. That adapter then acts as a concrete implementor or a component inside one. Bridge still owns separating the two dimensions of variation; Adapter handles API incompatibility with an existing component.

## 10. Self-check

**Scenario A:** The client calls **payment.process(order)**. The implementation side needs **openConnection()**, **authorize(amount)**, **capture(reference)**, and **closeConnection()**. Do the two APIs need to look the same?

**Hint:** No. **process(order)** is a high-level operation. The connection, authorization, and capture operations form an implementation protocol orchestrated by the abstraction. The implementor contract must clearly specify transaction state, error handling, and connection cleanup.

**Scenario B:** A **Report** class directly calls **HtmlBuilder.startTag()** and **HtmlBuilder.appendText()**. When adding Markdown, the team has to modify **Report**. Where does the problem lie?

**Hint:** The abstraction depends on a specific technology API. Define a neutral contract for document creation and let each concrete implementor translate those operations into HTML or Markdown.

**Scenario C:** **DocumentOutput** adds a **setHtmlCssClass()** method even though Markdown has no concept of CSS classes. Should this method stay in the shared contract?

**Hint:** No, if the abstraction does not need that specific capability. Keep the shared interface at the level of document semantics; CSS configuration can live specifically in **HtmlDocumentOutput** or a dedicated configuration mechanism.

When designing an implementor contract for Bridge, start from the business API the client needs, trace the capabilities the abstraction must delegate, and place a neutral interface over those capabilities. The two contracts may differ in shape and granularity, as long as the implementor provides the exact semantics the abstraction needs to complete its functionality.
