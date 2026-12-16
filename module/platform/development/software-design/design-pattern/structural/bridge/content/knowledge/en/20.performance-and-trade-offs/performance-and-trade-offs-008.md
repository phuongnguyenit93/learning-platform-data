# Choosing a Simpler Alternative When There Are Not Two Significant Axes of Change

Bridge solves a specific problem: an abstraction and its implementation have two dimensions of variation that need to evolve independently. If the system currently has only one significant axis of change, or combinations exist only in theory, introducing two hierarchies and a connecting layer can make the design harder to understand than the value it provides.

Start from the requirements you actually have. If a class performs one stable job, a simple interface suffices to swap backends, or an algorithm can be passed in when needed, use that structure. Only move to Bridge when there is evidence that two axes change independently and coupling them is creating real maintenance cost.

## 1. Bridge Has Structural Overhead

Bridge typically adds several moving parts:

- An abstraction holding a reference to an implementor.
- One or more refined abstractions extending business behavior.
- An implementor interface or abstract class.
- One or more concrete implementors.
- Creation and wiring mechanisms for both sides, usually in constructors, factories, or the composition root.

These parts establish a useful boundary when two dimensions truly need independence. Yet every boundary also requires naming, contracts, documentation, tests, and debugging effort. Readers must trace calls through the abstraction into the implementor; maintainers must understand which responsibilities belong on each side.

If an application has only one report type and one fixed PDF format, creating `Report`, `PdfRenderer`, and base classes solely to showcase Bridge adds indirection without solving any existing problem. A straightforward `ReportExporter` class can be easier to read and modify.

## 2. Verify Whether Two Independent Axes of Change Actually Exist

Before choosing Bridge, name both candidate dimensions and list concrete change requirements. For example:

| Question | Sign of two independent axes |
|---|---|
| What variants exist on the abstraction side? | Multiple business types with distinct data or rules |
| What variants exist on the implementation side? | Multiple backends or execution mechanisms with differing technical behavior |
| Do variants need to be combined in multiple ways? | Each abstraction type can work with multiple suitable implementors |
| Can both sides change independently? | Adding a business type does not touch backends; adding a backend does not touch business rules |
| Is there real cost from tight coupling? | Combinatorial classes, duplicated code, conditional branches, or wide-ranging edits |

Do not count an axis as independent merely because you can imagine a future variant. There should be at least one grounded requirement, roadmap item, or maintenance pressure. If there is currently only one abstraction type with multiple backends, a single dependency interface may suffice. If there is only one backend with multiple abstraction types, a single base class or business interface may be enough.

## 3. Example: A Single Export Format

Suppose the application needs to export invoices in one fixed text format. There is no requirement to export HTML, CSV, or other formats, nor is there a second document type. A direct implementation can suffice:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;

final class Invoice {
    private final String number;
    private final String customer;
    private final long total;

    Invoice(String number, String customer, long total) {
        this.number = number;
        this.customer = customer;
        this.total = total;
    }

    String number() {
        return number;
    }

    String customer() {
        return customer;
    }

    long total() {
        return total;
    }
}

final class InvoiceExporter {
    public void export(Invoice invoice, Path destination) throws IOException {
        String content = "Invoice: " + invoice.number()
                + "\nCustomer: " + invoice.customer()
                + "\nTotal: " + invoice.total();

        // Write the text representation of the invoice to the chosen destination.
        Files.writeString(destination, content);
    }
}
~~~

The `InvoiceExporter` class has one clear responsibility: exporting an invoice in the currently requested format. There is no need to build a `Report` hierarchy, a `Renderer` interface, and a single concrete renderer just to call it Bridge.

If a requirement later arises to store invoices elsewhere, you can extract storage into a small interface. If additional report types and independent formats arrive, reassess the structure then. The current design does not need to carry extension points that lack supporting evidence.

## 4. When Only One Dimension Varies, Choose a Matching Structure

A single axis of change can be handled with simpler structures:

| Current situation | Simpler option that may suffice | When to consider Bridge |
|---|---|---|
| One business type, one fixed backend | A single concrete class | When additional independent abstraction types and multiple backends appear |
| One business type, multiple swappable algorithms or backends | Interface and composition; Strategy if algorithm selection is the focus | When the abstraction side also develops multiple independently evolving variants |
| Multiple business types, one fixed execution mechanism | One shared abstraction, inheritance, or independent business classes | When the execution mechanism also gains multiple independent variants |
| Multiple business types, multiple execution mechanisms, flexible pairing needed | Bridge | This is where Bridge provides clear value |
| Multiple classes differing only by a few configuration values | Parameters, enums, or configuration | When differences become independent swappable behaviors |

Interfaces and composition do not automatically mean Bridge. They are general-purpose design tools. Bridge has a more specific structure featuring both an abstraction hierarchy and an implementor hierarchy connected via composition.

## 5. One Swappable Backend: A Small Interface Is Enough

Suppose the application has a single notification type, yet must send via email or SMS. If the business side has only one notification kind and does not need refined abstractions, you can define an interface for sending:

~~~java
interface MessageSender {
    void send(String recipient, String message);
}

final class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String message) {
        System.out.println("Send email to " + recipient + ": " + message);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String message) {
        System.out.println("Send SMS to " + recipient + ": " + message);
    }
}

final class NotificationService {
    private final MessageSender sender;

    NotificationService(MessageSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    public void notify(String recipient, String message) {
        sender.send(recipient, message);
    }
}
~~~

Here there is only one abstraction, `NotificationService`. The `MessageSender` interface makes delivery swappable and testing straightforward. If notification types do not yet have independent variants, adding `UrgentNotification`, `ReminderNotification`, `DigestNotification`, and a separate hierarchy could be premature.

If multiple notification types with distinct rules emerge later while email, SMS, push, and other channels also evolve independently, you can promote the structure to Bridge: refined abstractions hold content rules, while `MessageSender` becomes the implementor wired via composition.

## 6. Do Not Create Bridge Just to Avoid One Interface Edit

A reason often cited for adding an abstraction is wanting to avoid editing an interface when adding functionality. Yet every interface should represent a meaningful contract, not merely a wrapper around one concrete class.

For example, if the application has only `PdfExporter` and no need to swap implementations or test through a contract, creating:

~~~java
interface Exporter {
    void export(Invoice invoice);
}

final class PdfExporter implements Exporter {
    // ...
}
~~~

can be useful if the interface serves as an architectural boundary, is injected, or is used by multiple components. If there is only one caller and one stable implementation, it may also be an unnecessary layer of abstraction. The decision depends on module boundaries, testing needs, and real change plans.

Likewise, there is no need to create two Bridge hierarchies if only one side needs to be swappable. A single interface usually expresses the current degree of variation accurately.

## 7. Trade-off Between Class Count and Operational Complexity

When both axes genuinely grow, Bridge can cut down combinatorial classes. With `m` abstraction variants and `n` implementors, combinatorial inheritance can produce up to \(m \times n\) classes. Bridge generally requires roughly `m` refined abstractions and `n` concrete implementors, plus base classes/contracts.

However, class count is not the whole cost. Bridge also requires:

- Designing an implementor contract stable and meaningful across all implementations.
- Deciding where to instantiate, configure, and wire objects.
- Testing abstractions, implementors, and key pairs.
- Handling incompatible combinations if not every pair is valid.
- Tracing failures across multiple delegation layers.
- Managing backend lifecycles when implementors hold resources.

Therefore, do not assume Bridge is always simpler just because class count drops from a product to a sum. The payoff appears when the cost of independent change outweighs the cost of maintaining the new boundary.

| Aspect | Simple design | Bridge |
|---|---|---|
| Number of parts | Fewer classes and contracts | More parts with distinct roles |
| Reading call flow | Usually direct | Includes an extra delegation step |
| Adding a variant | May edit existing class or add a class | Usually extends only one side |
| Pairing variants | May be locked into a concrete class | Can select implementor via composition |
| Testing | Fewer layers | Must test each side and required pairs |
| Maintenance cost | Low when requirements are stable | Justified when two axes change independently |

## 8. Performance: Measure Real Cost Instead of Guessing

Bridge adds one method call through an implementor reference. In most applications, this cost is tiny relative to real work such as generating PDFs, making network calls, writing to a database, or accessing the file system. Do not reject Bridge out of unmeasured fear of one indirect dispatch.

Conversely, do not stack multiple delegation layers in a hot loop merely to abstract every tiny operation. If the abstraction and implementor are invoked millions of times on a latency-sensitive path, benchmark the real flow before and after the change. Use representative data, a warmed-up JVM, multiple runs, and measure both throughput and latency. Avoid inferring performance from a microbenchmark that does not reflect how the application runs.

In backend systems, major costs usually come from I/O, data allocation, serialization, or synchronization. Measure the actual bottleneck before optimizing structure.

## 9. Signs Bridge Is Being Applied Too Early

Revisit your design if one or more of these signs appear:

- One side has exactly one variant with no credible plan to change.
- The implementor interface is implemented by a single class and does not form a useful testing or module boundary.
- Refined abstractions add no distinct behavior; they merely forward calls.
- Concrete implementors are nearly identical, differing only by a constant or configuration value.
- Clients must maintain multiple factories and complex configuration for a simple task.
- The implementor contract contains many methods unused by several implementations.
- The team spends more time explaining the Bridge structure than the time it saves.
- There is no requirement to mix and match variants across both sides.

A specific sign to watch for is subclasses that differ only by name rather than data, behavior, or rules. In that case, parameters or configuration express the difference more clearly than a class hierarchy.

## 10. Signs It Is Time to Evolve Toward Bridge

Keeping a design simple does not mean leaving code untouched once requirements change. Evaluate Bridge when:

1. An abstraction dimension starts accumulating multiple variants with distinct data or rules.
2. An implementation dimension also has multiple backends that must be swapped or extended.
3. Existing classes combine both dimensions, such as `InvoicePdf`, `InvoiceHtml`, `AuditPdf`, and `AuditHtml`.
4. Adding one business type forces copying backend code; adding one backend forces copying business rules.
5. New combinations are needed without creating a subclass for every pair.
6. Both sides can be described by a stable, meaningful contract.

A practical rule is to verify against change history. If over the past few releases, changes to business types and backends consistently touch the same set of classes, that is evidence of tight coupling. If they change separately without significant cost, Bridge is not needed yet.

## 11. Migration Path From a Simple Design to Bridge

Once backed by evidence, refactor incrementally:

1. List current classes and split their names into the abstraction axis and implementation axis.
2. Compare the classes to pinpoint where business rules and backend code are mixed.
3. Choose an implementor contract that accurately represents the foundational operations the abstraction needs.
4. Extract the first backend into a concrete implementor while preserving behavior.
5. Update the abstraction to accept the implementor via its constructor or an appropriate injection mechanism.
6. Split business variants into refined abstractions if they have distinct data or behavior.
7. Wire objects at the composition root or factory.
8. Test valid combinations, failure cases, and business rules before and after refactoring.
9. Remove old combinatorial classes only after callers have migrated to the new structure.

You do not need to create every future concrete implementor during the initial refactor. Extract an existing backend, validate the contract, and migrate only the classes needed. Bridge should reflect existing or clearly requested variants.

## 12. Quick Decision Table

| Question | If "Yes" | If "No" |
|---|---|---|
| Are there multiple abstraction variants with distinct behavior? | Make room for a meaningful abstraction hierarchy | Do not create refined abstractions just to have subclasses |
| Are there multiple implementors that need independent swapping? | Define an implementor interface | A direct implementation may suffice |
| Do both dimensions have separate reasons to change? | Evaluate Bridge | Choose a simpler structure along the single varying axis |
| Are there real combinatorial classes or duplicated code? | Calculate the refactoring payoff | No need to split two hierarchies yet |
| Are all combinations valid and meaningful? | Can pair flexibly via composition | Model capabilities or restrict combinations first |
| Is the cost of the new boundary repaid by adaptability? | Apply Bridge with discipline | Keep the current design |

## 13. Checklist Before Choosing Bridge

- At least two dimensions of variation are required or have evidence of independent change.
- Each side has distinct responsibilities and data, not just a different class name.
- Combinations need to be paired flexibly between the two sides.
- The implementor contract can be defined without leaking concrete abstraction details.
- Splitting eliminates observable code duplication or cascading changes.
- The team knows where to instantiate, configure, and manage implementor lifecycles.
- The testing and debugging overhead of the new structure is acceptable.
- A simple interface, Strategy, or a direct class does not solve the current problem better.

Bridge is an option for managing two independently changing dimensions, not an objective every design must reach. When requirements are simple, favor a direct class, a small interface, or a modest inheritance structure. When two axes of variation become clear, evolve separately, and tight coupling incurs real cost, separate them with Bridge. Choosing the right timing keeps code readable today while preserving a clear evolution path for tomorrow.