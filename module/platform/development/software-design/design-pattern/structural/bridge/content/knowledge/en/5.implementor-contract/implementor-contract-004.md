# Representing Inputs and Results with Stable Data Types in Java

In Bridge, the **Implementor** interface is the contract that the **Abstraction** side relies on to request foundational operations. The contract becomes easy to substitute and extend when its input and output types are designed to be stable, carry clear meaning, and are not tied to any specific backend.

For example, if an abstraction side needs to export a document, the contract can accept a shared document model and return a shared export result. Both an HTML renderer and a Markdown renderer understand that model, while independently deciding how to produce output in their own formats. The abstraction does not need to know about an HTML library, writer classes, or proprietary response types from an external library.

This lesson focuses on how to choose and design Java data types for the Implementor contract: input types, result types, immutability, data semantics, error handling, and keeping the contract independent of implementation technology.

## 1. Why do data types in Implementor need to be stable?

A Java contract is not formed by method names alone. Parameter types and return types also define how the two sides exchange data. If a data type depends on a specific backend, the abstraction gets pulled into that backend's dependencies.

For example, a document-export interface might be declared like this:

~~~java
interface DocumentRenderer {
    HtmlPage render(HtmlDocument document);
}
~~~

This contract suits only an HTML representation. To add a Markdown renderer or a plain-text renderer, other implementations are forced to accept or return types outside their responsibility. The abstraction is also forced to understand `HtmlDocument` and `HtmlPage`.

A more neutral contract can use a `Document` model as input and `RenderedDocument` as output:

~~~java
interface DocumentRenderer {
    RenderedDocument render(Document document, RenderOptions options);
}
~~~

Here, `Document`, `RenderOptions`, and `RenderedDocument` describe data at a level all sides understand. The HTML renderer can produce HTML content; the Markdown renderer can produce Markdown content. Both still adhere to the same contract.

Stable data types bring several benefits:

- **Lower coupling:** the abstraction and its variants do not need to reference classes from a specific library or platform.
- **Easy substitutability:** ConcreteImplementors can replace one another if they honor the same input and output semantics.
- **Easy testability:** inputs can be constructed and outputs verified without initializing a real backend.
- **Easy extensibility:** adding a new implementation does not force changes to the shared data model when business needs remain unchanged.
- **Readability:** named data types convey the meaning of parameters and results better than a cluster of loose parameters or a generic object.

Stable here means the contract has low sensitivity to changing backend details and preserves consistent semantics across implementations. It does not mean a data type can never change. When business requirements evolve, the contract can still evolve in a controlled manner.

## 2. Choosing meaningful input types

### Use domain types instead of backend types

Implementor parameters should represent concepts understood by all sides. For example:

| Need | Suitable type in shared contract | Types to avoid if they expose a backend |
|---|---|---|
| Document content | `Document` | `HtmlDocument`, `PdfDocumentBuilder` |
| Export options | `RenderOptions` | `HtmlWriterConfig`, `PdfRendererSettings` |
| Point in time | `Instant` | proprietary timestamp class from an SDK |
| Duration | `Duration` | unlabeled integer without units |
| Identifier | `DocumentId` or `UUID` | key object specific to a database client |
| Resource address | `URI` | URL type existing only in a single library |

A data type can come from the Java standard library, the application's domain model, or a shared module. What matters is whether the type has clear meaning and avoids forcing every implementation to depend on a specific technology.

### Avoid confusing clusters of loose parameters

A method with too many primitive parameters often makes calls hard to read:

~~~java
RenderedDocument render(
        String title,
        String body,
        String language,
        boolean includeIndex,
        int pageWidth,
        int pageHeight
);
~~~

Callers must remember the order and meaning of each parameter. Adjacent `int` parameters are easy to swap by mistake, and the units for `pageWidth` and `pageHeight` are unclear.

Related fields can be grouped into named types:

~~~java
RenderedDocument render(Document document, RenderOptions options);
~~~

`Document` describes the content to export. `RenderOptions` describes the options applied for the export. When reading the call site, developers can immediately tell which data groups are being passed.

Do not dump everything into a `Map<String, Object>` just to avoid declaring types. That discards compile-time type checking, forcing implementers to guess key names and cast values when reading data. Only use generic structures when the domain truly requires dynamic keys and the contract clearly documents its rules.

### Use dedicated types when units or meanings must be distinguished

An `int` can represent a page count, pixel count, byte count, or retry count. Even though all are integers, they are not semantically interchangeable. If confusing units could cause bugs, name fields explicitly or create clearly named value objects.

For APIs using standard units, `Duration` represents a span of time and `Instant` represents a point on the timeline. If the contract uses custom measurements, include the unit in the field name or data type. For example, `widthInPixels` is clearer than `width`.

## 3. Designing immutable data types

Input data should remain in a stable state throughout the call. If the abstraction or another component modifies the section list after passing it to the renderer, the outcome could depend on when the implementation reads the data.

Java `record` is well suited for representing many small value objects and DTOs. Record components are final, and a record provides a constructor, accessors, `equals`, `hashCode`, and `toString`. However, records are only shallowly immutable: if a component is a mutable list or array, the inner data can still be modified.

For collections, create unmodifiable copies using `List.copyOf`, `Set.copyOf`, or `Map.copyOf`. For arrays or mutable objects, consider defensive copying both on receipt and on return.

Example:

~~~java
import java.util.List;
import java.util.Objects;

record DocumentSection(String heading, String body, String summary) {
    DocumentSection {
        Objects.requireNonNull(heading, "heading");
        Objects.requireNonNull(body, "body");
        Objects.requireNonNull(summary, "summary");
    }
}

record Document(String title, List<DocumentSection> sections) {
    Document {
        Objects.requireNonNull(title, "title");
        sections = List.copyOf(
                Objects.requireNonNull(sections, "sections")
        );
    }
}

record RenderOptions(boolean includeTableOfContents) {
}
~~~

In this example:

- `DocumentSection` represents a content section with clearly named fields.
- `Document` bundles a title and a list of sections into one meaningful input.
- `List.copyOf` creates an unmodifiable list and rejects `null` elements.
- `RenderOptions` represents options using a dedicated type rather than adding loose boolean parameters to the method.

The types above use records, available since Java 16. If a project targets an older Java version, the same contract can be implemented with a `final class`, `private final` fields, a validating constructor, and accessors.

## 4. Designing implementation-independent result types

Return types must also be neutral. If `DocumentRenderer` returns `HtmlPage`, every implementation has to produce an HTML object. If it returns `PdfFileHandle`, the abstraction has to understand a PDF library type. That is a sign the contract leaks implementation details.

Instead, return a type that represents the result at the application level. For example:

~~~java
record RenderedDocument(
        String content,
        String mediaType,
        String fileExtension
) {
    RenderedDocument {
        Objects.requireNonNull(content, "content");
        Objects.requireNonNull(mediaType, "mediaType");
        Objects.requireNonNull(fileExtension, "fileExtension");

        if (!fileExtension.startsWith(".")) {
            throw new IllegalArgumentException(
                    "fileExtension must start with a dot"
            );
        }
    }
}
~~~

The result type conveys:

- `content`: the generated content.
- `mediaType`: the content type following MIME conventions, such as `text/html; charset=UTF-8`.
- `fileExtension`: the suggested file extension, such as `.html` or `.md`.

The abstraction or client can process `RenderedDocument` without checking which renderer produced it. If the result is binary data instead of text, a dedicated result type with `byte[]` can be used; in that case, defensive copying is needed so the caller cannot mutate the generated content or alter internally stored data.

Do not add fields meaningful to only one implementation into the shared result type. If an HTML renderer needs a DOM tree for a specialized feature, that can be a separate API on the HTML integration class. The shared Bridge contract should return only the information common consumers genuinely need.

## 5. Complete Bridge example in Java

The example below separates two dimensions of variation:

- Abstraction side: full view and summary view.
- Implementation side: HTML renderer and Markdown renderer.

The `DocumentRenderer` contract accepts `Document` along with `RenderOptions` and returns `RenderedDocument`. These types describe shared data without depending on any specific export library.

~~~java
import java.util.List;
import java.util.Objects;

record DocumentSection(String heading, String body, String summary) {
    DocumentSection {
        Objects.requireNonNull(heading, "heading");
        Objects.requireNonNull(body, "body");
        Objects.requireNonNull(summary, "summary");
    }
}

record Document(String title, List<DocumentSection> sections) {
    Document {
        Objects.requireNonNull(title, "title");
        sections = List.copyOf(
                Objects.requireNonNull(sections, "sections")
        );
    }
}

record RenderOptions(boolean includeTableOfContents) {
}

record RenderedDocument(
        String content,
        String mediaType,
        String fileExtension
) {
    RenderedDocument {
        Objects.requireNonNull(content, "content");
        Objects.requireNonNull(mediaType, "mediaType");
        Objects.requireNonNull(fileExtension, "fileExtension");
        if (!fileExtension.startsWith(".")) {
            throw new IllegalArgumentException(
                    "fileExtension must start with a dot"
            );
        }
    }
}

// Implementor: contract using shared data types.
interface DocumentRenderer {
    RenderedDocument render(Document document, RenderOptions options);
}

// ConcreteImplementor: represents the document as HTML.
final class HtmlDocumentRenderer implements DocumentRenderer {
    @Override
    public RenderedDocument render(
            Document document,
            RenderOptions options
    ) {
        StringBuilder out = new StringBuilder();
        out.append("<!doctype html><html><body>");
        out.append("<h1>").append(escapeHtml(document.title())).append("</h1>");

        if (options.includeTableOfContents()) {
            out.append("<ol>");
            for (DocumentSection section : document.sections()) {
                out.append("<li>")
                   .append(escapeHtml(section.heading()))
                   .append("</li>");
            }
            out.append("</ol>");
        }

        for (DocumentSection section : document.sections()) {
            out.append("<section><h2>")
               .append(escapeHtml(section.heading()))
               .append("</h2><p>")
               .append(escapeHtml(section.body()))
               .append("</p></section>");
        }
        out.append("</body></html>");

        return new RenderedDocument(
                out.toString(),
                "text/html; charset=UTF-8",
                ".html"
        );
    }

    private String escapeHtml(String value) {
        return value.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                    .replace("\"", "&quot;")
                    .replace("'", "&#39;");
    }
}

// ConcreteImplementor: represents the same data as Markdown.
final class MarkdownDocumentRenderer implements DocumentRenderer {
    @Override
    public RenderedDocument render(
            Document document,
            RenderOptions options
    ) {
        StringBuilder out = new StringBuilder();
        out.append("# ").append(document.title()).append("\n\n");

        if (options.includeTableOfContents()) {
            out.append("## Table of Contents\n\n");
            for (DocumentSection section : document.sections()) {
                out.append("- ").append(section.heading()).append("\n");
            }
            out.append("\n");
        }

        for (DocumentSection section : document.sections()) {
            out.append("## ").append(section.heading()).append("\n\n")
               .append(section.body()).append("\n\n");
        }

        return new RenderedDocument(
                out.toString(),
                "text/markdown; charset=UTF-8",
                ".md"
        );
    }
}

// Abstraction: orchestrates data and delegates to the Implementor.
abstract class DocumentView {
    private final DocumentRenderer renderer;

    protected DocumentView(DocumentRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public final RenderedDocument render(
            Document source,
            RenderOptions options
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(options, "options");
        return renderer.render(prepare(source), options);
    }

    protected abstract Document prepare(Document source);
}

// RefinedAbstraction: keeps the full content.
final class FullDocumentView extends DocumentView {
    FullDocumentView(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected Document prepare(Document source) {
        return source;
    }
}

// RefinedAbstraction: replaces the body with the summary.
final class SummaryDocumentView extends DocumentView {
    SummaryDocumentView(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected Document prepare(Document source) {
        List<DocumentSection> summaries = source.sections().stream()
                .map(section -> new DocumentSection(
                        section.heading(),
                        section.summary(),
                        section.summary()
                ))
                .toList();
        return new Document(source.title(), summaries);
    }
}

public class StableBridgeContractDemo {
    public static void main(String[] args) {
        Document source = new Document(
                "Software Design",
                List.of(
                        new DocumentSection(
                                "Bridge",
                                "Bridge separates abstraction and implementation.",
                                "Bridge separates two dimensions of variation."
                        ),
                        new DocumentSection(
                                "Implementor",
                                "Implementor declares foundational operations.",
                                "Implementor is the operation contract."
                        )
                )
        );
        RenderOptions options = new RenderOptions(true);

        DocumentView fullHtml =
                new FullDocumentView(new HtmlDocumentRenderer());
        DocumentView summaryMarkdown =
                new SummaryDocumentView(new MarkdownDocumentRenderer());

        RenderedDocument html = fullHtml.render(source, options);
        RenderedDocument markdown = summaryMarkdown.render(source, options);

        System.out.println(html.mediaType() + " " + html.fileExtension());
        System.out.println(markdown.mediaType() + " " + markdown.fileExtension());
    }
}
~~~

### Analyzing the contract in the example

| Data type | Role in the contract | Reason for use |
|---|---|---|
| `Document` | Primary input | Describes the document in a shared model |
| `DocumentSection` | Input component | Groups heading, body, and summary |
| `RenderOptions` | Configuration input | Gives options clear names and types |
| `RenderedDocument` | Result | Provides content together with shared metadata |
| `DocumentRenderer` | Implementor | Declares the data-exchange signature between both sides |

`HtmlDocumentRenderer` and `MarkdownDocumentRenderer` receive the same input type, the same options, and return the same result type. Each class decides its own representation. `FullDocumentView` and `SummaryDocumentView` can pair with either renderer without changing the contract's data types.

This example also illustrates an important principle: the abstraction can transform data according to its needs before handing it to the Implementor. `SummaryDocumentView` creates a new `Document` containing summary content; it does not need to pass a separate `SummaryHtmlDocument` class to the HTML renderer.

## 6. Stable types do not mean one type for everything

Overly generic contracts are hard to use and error-prone. Common types should be selected intentionally:

| Type | When appropriate | Things to watch out for |
|---|---|---|
| Primitive or wrapper (`int`, `long`, `boolean`) | Simple values with clear meaning | Parameter names must clarify units and roles |
| `String` | Genuine text | Do not use strings to encode structured data or arbitrary state |
| `enum` | Finite, stable set of choices | Adding new values can affect switch statements or exhaustive callers |
| `record` | Relatively simple immutable value objects or DTOs | Shallow immutability; mutable collections and fields must be protected |
| `List<T>`, `Set<T>`, `Map<K,V>` | Collection data with explicit element types | Specify ordering, uniqueness, nullability, and mutability |
| Domain interface | Multiple value types sharing behavior | Contract must stay small and have consistent semantics |
| `Optional<T>` | Results that may lack a value in return APIs | Do not use as a default parameter type for every optional field |

Do not replace every type with `Object`, `Map`, or `byte[]` merely because they can hold many shapes of data. Those types may be necessary at generic boundaries, yet still require clear structure and rules. A `byte[]` does not tell you whether it is a PNG image, a PDF file, or compressed data; add metadata or create a result type expressing the format.

Similarly, you do not always need a separate class for every field. If `String title` is already clear and carries no special rules, keeping the simple type makes sense. Introduce a new type when it represents a concept, constraint, or unit that a primitive type cannot safely express.

## 7. Nulls, errors, and data ownership

A stable contract must specify how invalid data and unsuccessful outcomes are handled. Otherwise, each ConcreteImplementor might choose a different approach, making it hard for the abstraction to swap implementations.

### Specifying nulls and invalid data

Explicitly decide which parameters are required and which are allowed to be absent. For required parameters, validate with `Objects.requireNonNull` in the constructor or at the start of the method. For cases that may be absent, consider `Optional<T>` in return types or a dedicated status type rather than undocumented `null` values.

Validate domain constraints at value-object construction time. For example, `fileExtension` must start with a dot; dimensions must be positive; durations must be non-negative if the domain forbids negative values. When every implementation receives the same pre-validated type, they do not have to repeat the same basic checks.

### Specifying error reporting

There are two common approaches:

- Use exceptions for invalid input, configuration errors, or failures that prevent the operation from continuing.
- Return a result type with status when failure is an expected business outcome that the caller needs to handle as a normal branch.

If you choose a result type, design structured status instead of returning arbitrary error message strings. For instance, `ExportResult` can hold `success`, `RenderedDocument`, and a standardized error code. In modern Java, sealed interfaces and records can represent result variants; in older Java versions, regular interfaces or classes can be used.

What matters is that every ConcreteImplementor obeys the same rules: identical error categories are represented consistently, errors are never silently ignored, and fake success results are never returned.

### Specifying data ownership

If an input type contains mutable collections or arrays, decide whether the implementation is permitted to retain references after the method returns. For synchronous contracts, input data should usually be treated as read-only without retaining mutable references unless explicitly required. For asynchronous tasks, specify whether data is copied or ownership is transferred before the caller may mutate it.

For binary results, protect arrays:

~~~java
import java.util.Arrays;
import java.util.Objects;

final class BinaryContent {
    private final byte[] bytes;

    BinaryContent(byte[] bytes) {
        this.bytes = Arrays.copyOf(
                Objects.requireNonNull(bytes, "bytes"),
                bytes.length
        );
    }

    public byte[] bytes() {
        return Arrays.copyOf(bytes, bytes.length);
    }
}
~~~

The constructor copies the incoming array, and the accessor returns another copy. Consequently, callers cannot modify the data stored inside `BinaryContent` via either the original array or the array returned by the accessor.

## 8. Evolving the contract without breaking implementations

When adding a field or operation to shared types, review all existing ConcreteImplementors and callers. A seemingly minor change can force updates across many classes or produce incorrect default behavior.

Several principles:

- Add a field only when the requirement truly belongs to the shared model, not to a single backend's proprietary need.
- Prefer constructors and factories with clear invariants; avoid letting objects exist in half-valid states.
- When adding options, use a named options type with well-defined defaults. Do not keep adding loose booleans to every method signature.
- When a capability is supported by only some implementations, consider a separate capability interface or a capability-describing result. Do not assume every implementation supports it just because one concrete class has that method.
- When changing a field's meaning, name, or unit, treat it as a breaking contract change and update callers, documentation, and tests accordingly.

If multiple protocol versions or data formats must be supported, represent the version at the exchange boundary when genuinely needed. Do not add version numbers to every value object if components inside the same process always share one model and have no cross-version compatibility requirement.

## 9. Verifying the contract with shared tests

Because ConcreteImplementors must obey the same contract, you can build a shared test suite. Each implementation runs the same test cases with equivalent input data.

For example, with `DocumentRenderer`, tests can verify:

1. Results always contain valid `content`, `mediaType`, and `fileExtension`.
2. Documents with a valid title and sections are processed in the expected order.
3. When `includeTableOfContents` is enabled, the output includes the corresponding table of contents.
4. Input data is not mutated after rendering.
5. Invalid inputs are reported under the same rules across implementations.
6. Output metadata matches the format produced by the implementation.

A shared test can accept a `DocumentRenderer` parameter, then run against both `HtmlDocumentRenderer` and `MarkdownDocumentRenderer`. If an implementation fails to satisfy the same semantics, it does not properly fulfill the contract even if its Java signatures look compatible.

## 10. Checklist for designing Implementor data types

Before finalizing an Implementor method signature, verify:

- Input types describe shared concepts understood by both the abstraction and the implementations.
- Data types do not pull in SDKs, writers, builders, or responses specific to one backend.
- Parameters have clear names, types, and units; structured data is not arbitrarily stuffed into `Object` or `Map`.
- Result types convey all information the caller needs without exposing internal implementation classes.
- Collections, arrays, and mutable fields have clear immutability or ownership rules.
- Nulls, invalid data, and execution errors are handled consistently.
- Parameter and result semantics remain intact when swapping ConcreteImplementors.
- Each implementation can be tested using the same data and the same contract expectations.

When these points are ensured, the Implementor becomes a stable data-exchange boundary between the two dimensions of Bridge. The abstraction can work with a shared model while each ConcreteImplementor converts that model into its own format or technology without forcing the remaining parts of the system to depend on internal details.
