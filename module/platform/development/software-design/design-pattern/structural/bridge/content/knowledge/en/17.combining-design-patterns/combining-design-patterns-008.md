# Placing Bridge in Layered Architecture and Evaluating Boundaries with Ports and Adapters

Bridge is an object-level design pattern: it separates two dimensions of variation, **abstraction** and **implementation**, and connects them via composition through a contract. Ports and Adapters (also known as Hexagonal Architecture) is a way of structuring application architecture: it places communication ports at the application boundary and lets external adapters translate between those ports and concrete technologies or protocols.

The two ideas can be used together, but they answer different questions. Bridge asks: “How can two hierarchies evolve independently?”. Ports and Adapters asks: “How do we keep the application core independent of frameworks, databases, devices, or external services?”. A single interface can simultaneously serve as Bridge's `Implementor` and an architectural outbound port, but only when its structure and responsibilities genuinely fit both goals.

## Placing Bridge Across Application Layers

In a layered architecture, you commonly encounter layers such as Presentation, Application, Domain, and Infrastructure. Layer names and counts vary across projects, but a common division of responsibilities is:

| Layer | Responsibility | Example in a Reporting System |
|---|---|---|
| **Presentation** | Receives requests from HTTP, UI, or CLI; translates requests into application calls. | `ReportController` handles report download requests. |
| **Application** | Orchestrates use cases, selects report types, and invokes required capabilities via contracts. | `GenerateReport`, `SalesReport`, `AuditReport`, `ReportRenderer` port. |
| **Domain** | Holds core business rules and domain models. | `SalesSummary`, `AuditEvent`, revenue calculations. |
| **Infrastructure** | Connects to frameworks, libraries, file systems, services, and concrete devices. | `HtmlReportRenderer`, `MarkdownReportRenderer`, document export libraries. |
| **Bootstrap / Composition root** | Instantiates concrete classes, configures, and injects dependencies into consumers. | `ReportConfiguration` wires reports with renderers. |

Bridge typically sits in the behavioral modeling part of Application or an appropriate component in Presentation. The Abstraction describes the high-level behavior clients need; the Implementor contract describes the foundational operations the abstraction delegates. Concrete Implementors live where their technical details belong—usually Infrastructure.

In the reporting example, the two dimensions of variation are:

- **Report type:** `SalesReport` and `AuditReport` decide content and document creation rules.
- **Rendering mechanism:** `HtmlReportRenderer` and `MarkdownReportRenderer` decide how to turn a neutral document into output.

If you created classes for every pair, you might have `SalesHtmlReport`, `SalesMarkdownReport`, `AuditHtmlReport`, and `AuditMarkdownReport`. Bridge lets each report type pair with a renderer through an interface without dedicated combination classes.

```mermaid
flowchart TB
    UI[Presentation: ReportController]
    subgraph APP[Application core]
        R[ReportView / SalesReport / AuditReport]
        P[ReportRenderer interface<br/>Implementor / outbound port]
        R -->|delegates| P
    end
    subgraph INFRA[Infrastructure]
        H[HtmlReportRenderer]
        M[MarkdownReportRenderer]
        H -. implements .-> P
        M -. implements .-> P
    end
    BOOT[Bootstrap / Composition root]
    UI --> R
    BOOT -->|instantiates and injects dependencies| R
    BOOT --> H
    BOOT --> M
```

Source-code dependency arrows should point inward toward contracts in the core: Application defines the interfaces it needs; Infrastructure implements those interfaces. The composition root is allowed to know both abstraction and concrete classes in order to wire them together.

## Bridge and Ports and Adapters Are Not the Same Concept

Ports and Adapters describes architectural boundaries:

- **Inbound port** is a use-case entry point callable by external actors. It may be an application interface or a published use-case API.
- **Inbound adapter** translates an external protocol into calls to an inbound port. Examples: REST controller, CLI handler, or message consumer.
- **Outbound port** is a contract defined by the application for an external capability the application needs. Examples: saving documents, sending emails, reading a clock, or rendering reports.
- **Outbound adapter** implements an outbound port using a concrete technology. Examples: an adapter for PostgreSQL, an email service, or a PDF library.

Bridge, on the other hand, is an object structure:

- Abstraction provides high-level behavior.
- Refined Abstraction extends that behavior.
- Implementor defines foundational operations.
- Concrete Implementor carries out foundational operations per mechanism.

Thus, an outbound port can be Bridge's Implementor contract, and outbound adapters can be Concrete Implementors. However, this is not automatically true for every port. If a use case simply calls one persistence port to store data, Ports and Adapters may be needed to protect the infrastructure boundary without having two variation hierarchies requiring Bridge.

| Design Question | Bridge | Ports and Adapters |
|---|---|---|
| Scope | Class/object-level design pattern. | Application or system architecture. |
| Primary problem | Decouple two dimensions of variation so they scale independently. | Isolate the application core from external protocols and technologies. |
| Central elements | Abstraction holds Implementor via composition. | Application core defines ports; adapters translate communication at boundaries. |
| Are two hierarchies required? | Typically has two independent sides of variation, even if each starts with one class. | No. One port and one adapter can still form a useful boundary. |
| Can implementation be swapped at runtime? | Possible, though not mandatory. | Possible via composition/configuration, though not the defining goal of the architecture. |
| Example | `SalesReport` uses `HtmlReportRenderer` or `MarkdownReportRenderer`. | `GenerateReport` calls `ReportRenderer` port; adapters use HTML or Markdown libraries. |

## Java Example: Bridge Inside the Application/Infrastructure Boundary

In this example, `ReportView` is the Abstraction. `SalesReport` and `AuditReport` are Refined Abstractions. `ReportRenderer` is the Implementor contract and also the outbound port owned by Application. Two concrete renderers in Infrastructure implement that port.

### Contract and Neutral Data Model in Application

`ReportDocument` represents content produced according to business rules. It contains no HTML tags, Markdown markers, or rendering library types.

```java
package app.report;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class ReportDocument {
    private final String title;
    private final List<String> lines;

    public ReportDocument(String title, List<String> lines) {
        this.title = Objects.requireNonNull(title, "title");
        Objects.requireNonNull(lines, "lines");
        this.lines = Collections.unmodifiableList(
                new ArrayList<String>(lines));
    }

    public String title() {
        return title;
    }

    public List<String> lines() {
        return lines;
    }
}
```

```java
package app.report;

// Bridge Implementor contract and Application outbound port.
public interface ReportRenderer {
    byte[] render(ReportDocument document);
}
```

The abstraction holds the `ReportRenderer` interface, not `HtmlReportRenderer` or `MarkdownReportRenderer`:

```java
package app.report;

import java.util.Objects;

public abstract class ReportView {
    private final ReportRenderer renderer;

    protected ReportView(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public final byte[] generate() {
        ReportDocument document = createDocument();
        return renderer.render(document);
    }

    protected abstract ReportDocument createDocument();
}
```

Refined abstractions generate content according to their own rules:

```java
package app.report;

import java.util.Arrays;

public final class SalesReport extends ReportView {
    private final long revenue;
    private final int orderCount;

    public SalesReport(ReportRenderer renderer,
                       long revenue, int orderCount) {
        super(renderer);
        if (revenue < 0 || orderCount < 0) {
            throw new IllegalArgumentException("values must be non-negative");
        }
        this.revenue = revenue;
        this.orderCount = orderCount;
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument("Sales summary", Arrays.asList(
                "Revenue: " + revenue,
                "Orders: " + orderCount));
    }
}
```

```java
package app.report;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class AuditReport extends ReportView {
    private final List<String> events;

    public AuditReport(ReportRenderer renderer, List<String> events) {
        super(renderer);
        this.events = Collections.unmodifiableList(
                new ArrayList<String>(events));
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument("Audit log", events);
    }
}
```

Application determines the data and content order. It knows nothing about HTML escaping or Markdown syntax.

### Concrete Implementors and Outbound Adapters in Infrastructure

The classes below implement `ReportRenderer`. In an application using Ports and Adapters, they are also outbound adapters. They could invoke real rendering libraries; the example uses string formatting to make the boundary clear.

```java
package infrastructure.render;

import app.report.ReportDocument;
import app.report.ReportRenderer;
import java.nio.charset.StandardCharsets;

public final class MarkdownReportRenderer implements ReportRenderer {
    @Override
    public byte[] render(ReportDocument document) {
        StringBuilder output = new StringBuilder();
        output.append("# ").append(document.title());
        for (String line : document.lines()) {
            output.append("\n- ").append(line);
        }
        return output.toString().getBytes(StandardCharsets.UTF_8);
    }
}
```

```java
package infrastructure.render;

import app.report.ReportDocument;
import app.report.ReportRenderer;
import java.nio.charset.StandardCharsets;

public final class HtmlReportRenderer implements ReportRenderer {
    @Override
    public byte[] render(ReportDocument document) {
        StringBuilder output = new StringBuilder("<h1>");
        output.append(escape(document.title())).append("</h1><ul>");
        for (String line : document.lines()) {
            output.append("<li>").append(escape(line)).append("</li>");
        }
        output.append("</ul>");
        return output.toString().getBytes(StandardCharsets.UTF_8);
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}
```

Notice the dependency direction: classes in `infrastructure.render` import `app.report.ReportRenderer` and `ReportDocument`; Application does not import Infrastructure. This keeps dependencies pointing inward toward the core. The fact that renderers are Bridge Concrete Implementors does not alter the architectural dependency rule.

### Composition Root Connects Both Sides

The composition root resides in bootstrap or application configuration. It is permitted to know concrete classes to instantiate the right combinations:

```java
package bootstrap;

import app.report.ReportView;
import app.report.SalesReport;
import infrastructure.render.HtmlReportRenderer;
import infrastructure.render.MarkdownReportRenderer;

public final class ReportConfiguration {
    public ReportView createSalesHtmlReport() {
        return new SalesReport(new HtmlReportRenderer(), 125000, 320);
    }

    public ReportView createSalesMarkdownReport() {
        return new SalesReport(new MarkdownReportRenderer(), 125000, 320);
    }
}
```

The client in Presentation only needs to receive the abstraction:

```java
package presentation;

import app.report.ReportView;

public final class ReportController {
    private final ReportView report;

    public ReportController(ReportView report) {
        this.report = report;
    }

    public byte[] download() {
        return report.generate();
    }
}
```

When changing formats, bootstrap instantiates a different renderer. `SalesReport` and `ReportController` do not need to know which rendering library is in use. When adding `InventoryReport`, the new class can reuse existing renderers. That is the Bridge benefit; having renderers placed in Infrastructure and injected via an outbound port is the Ports and Adapters benefit.

## When Is an Implementor Contract Also an Outbound Port?

An interface can serve both roles simultaneously if these conditions are met:

1. It describes a capability needed by the Application layer without exposing a specific library's API.
2. The abstraction holds and delegates through that interface to separate an implementation dimension from the abstraction dimension.
3. Concrete implementations live on the outside and depend on the contract owned by the core.
4. The operations and exchanged data have stable semantics suitable for every permitted implementor.

For instance, `ReportRenderer` meets these criteria: Application needs the capability to render a `ReportDocument`; multiple renderers can implement it; multiple report types can use each renderer.

Conversely, an `OrderRepository` port with only one PostgreSQL adapter used by one use case can still be very valuable even without Bridge. That port shields Application from the database. Without an independent abstraction dimension meant to combine with multiple implementations, there is no need to label that structure as Bridge.

## Do Not Confuse Bridge with Adapter in Ports and Adapters

In Ports and Adapters, the word “adapter” refers to a component translating between an external protocol and an application port. In Design Patterns, Adapter is a structural pattern that converts an existing interface into an interface a client expects. An outbound adapter may use the Adapter pattern internally, yet the two terms are not synonymous in all cases.

For example, if an older HTML library has an API `LegacyHtmlEngine.convert(String)`, a class `LegacyHtmlRendererAdapter implements ReportRenderer` can convert `ReportDocument` into a string and call the legacy library. This class is an outbound adapter at the architectural level and uses the Adapter pattern at the object level. Bridge remains the relationship between `ReportView` and `ReportRenderer` so that report types and renderers evolve independently.

## Code Placement and Package Decisions

One way to organize packages could be:

```text
reporting/
  presentation/
    ReportController.java
  application/
    report/
      ReportView.java
      SalesReport.java
      AuditReport.java
      ReportDocument.java
    port/
      ReportRenderer.java
  infrastructure/
    render/
      HtmlReportRenderer.java
      MarkdownReportRenderer.java
      LegacyHtmlRendererAdapter.java
  bootstrap/
    ReportConfiguration.java
```

Package names matter less than dependency rules:

- Presentation calls the Application API and does not instantiate concrete renderers itself.
- Application owns the abstraction, exchanged data, and required ports.
- Infrastructure implements ports and is allowed to depend on technical libraries.
- Bootstrap wires concrete classes and supplies dependencies to Presentation/Application.
- Application does not import Infrastructure; Concrete Implementors do not import `SalesReport` or `AuditReport`.

Do not put every interface into a `common` package just because they are interfaces. Place contracts close to the side that owns the need. `ReportRenderer` belongs to Application because Application needs the rendering capability; `HtmlReportRenderer` belongs to Infrastructure because it contains HTML details.

## When Should Bridge Not Be Added?

The fact that Ports and Adapters already provides a port and adapter does not mean the system needs Bridge. Bridge is valuable when two dimensions of variation have independent reasons to change and are expected to scale separately. If there is only one abstraction type, one stable implementation, and no need to extend along two axes, a plain port may suffice.

Avoid adding an abstraction hierarchy just to make a diagram resemble GoF. Every class, interface, and delegation layer carries reading and maintenance cost. Add Bridge when it removes tight coupling between real dimensions of variation.

## Testing Boundaries

Each responsibility can be tested independently:

- **Application/Bridge test:** use `FakeReportRenderer` to record `ReportDocument`, then verify `SalesReport` produces the right title, values, and item order.
- **Contract test:** run the same test suite against `HtmlReportRenderer` and `MarkdownReportRenderer` to verify both accept the same data model and handle errors per contract.
- **Adapter test:** if wrapping a legacy library, verify conversion from `ReportDocument` to the legacy API is accurate and loses no data.
- **Composition test:** verify configuration pairs the right report type with the corresponding renderer.
- **Inbound adapter test:** verify the controller translates requests into use-case calls and returns results per the HTTP/CLI protocol.

You do not need to test every combination against real external services. Test the contract of each concrete implementor, supported pairs, and the wiring point. When the compatibility matrix is incomplete, the factory or composition root should reject invalid pairs before the use case runs.

## Common Design Mistakes

- **Equating every port with Bridge.** Ports protect the application boundary; only when a port participates in separating two independent dimensions of variation does Bridge apply.
- **Equating every outbound adapter with a Concrete Implementor.** An adapter may simply translate a protocol for one use case, rather than being a branch in a Bridge implementor hierarchy.
- **Letting Application import Infrastructure classes.** Dependencies then point outward, and swapping libraries leaks into the core.
- **Letting Concrete Implementors know Refined Abstractions.** A renderer should not accept `SalesReport` or `AuditReport`; it should accept a neutral `ReportDocument`.
- **Putting business rules inside the renderer.** The renderer only converts the document model into a format; calculating revenue or filtering events belongs to business logic.
- **Wiring in multiple places.** If controllers, domain services, and use cases all instantiate renderers themselves, configuration can become inconsistent. Centralize wiring at the composition root.
- **Adding Bridge solely to swap implementations at runtime.** Swapping dependencies is not sufficient proof that Bridge is needed; there must be two independent dimensions of variation.

## Boundary Review Questions

Before accepting a design, check:

1. Are abstraction and implementation genuinely two independent axes of change?
2. Is the Implementor contract defined on the side that needs the capability?
3. Does the Concrete Implementor depend on the contract and its technology, without depending on the client or refined abstractions?
4. Does this port protect Application from an external system, or is it merely an internal interface between two variants? Can it serve both roles?
5. Is the adapter translating a protocol/interface, or simply being used as a generic name for every concrete implementation?
6. Is the composition root the sole place selecting and connecting concrete classes?
7. If Bridge were removed, would combination classes per variant pair or concrete-type dependencies emerge?

Bridge and Ports and Adapters complement one another when each idea is used at its proper level. Ports and Adapters keeps the application core independent of infrastructure; Bridge keeps two dimensions of variation within an independent object structure. A single interface can serve as both an Implementor and an outbound port at the same time, but that decision should stem from its actual responsibilities rather than merely because both are declared as an `interface` in Java.
